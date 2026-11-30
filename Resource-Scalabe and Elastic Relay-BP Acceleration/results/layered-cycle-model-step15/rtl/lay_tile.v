// Layered min-sum check-update datapath tile, W lanes (W power of two). Plain Verilog-2001 for open-source synthesis and iverilog.
// ASSUMPTIONS (not taken from the project's RTL): message width MW=18 signed, belief width LW=22 signed, symmetric saturation +-(2^(MW-1)-1) for messages, +-(2^(LW-1)-1) for beliefs,
// normalization alpha = 28/32 as (out*28+16)>>5. No memories here: L/mu read and write ports are outside the tile.
`timescale 1ns/1ps
module m2node #(parameter MW=17, IW=9) (
  input [MW-1:0] a1, a2, input [IW-1:0] ai, input [MW-1:0] b1, b2, input [IW-1:0] bi,
  output [MW-1:0] o1, o2, output [IW-1:0] oi);
  wire bwin = b1 < a1;
  assign o1 = bwin ? b1 : a1;
  assign oi = bwin ? bi : ai;
  wire [MW-1:0] lose1 = bwin ? a1 : b1;
  wire [MW-1:0] win2  = bwin ? b2 : a2;
  assign o2 = (lose1 < win2) ? lose1 : win2;
endmodule

module m2tree #(parameter N=16, MW=17, IW=9, BASE=0) (
  input [N*MW-1:0] m1, input [N*MW-1:0] m2, output [MW-1:0] o1, o2, output [IW-1:0] oi);
  generate
    if (N==1) begin : leaf
      assign o1 = m1; assign o2 = m2; assign oi = BASE;
    end else begin : split
      wire [MW-1:0] l1, l2, r1, r2; wire [IW-1:0] li, ri;
      m2tree #(N/2, MW, IW, BASE)       L (m1[(N/2)*MW-1:0], m2[(N/2)*MW-1:0], l1, l2, li);
      m2tree #(N/2, MW, IW, BASE+N/2)   R (m1[N*MW-1:(N/2)*MW], m2[N*MW-1:(N/2)*MW], r1, r2, ri);
      m2node #(MW, IW) M (l1, l2, li, r1, r2, ri, o1, o2, oi);
    end
  endgenerate
endmodule

// Pass 1: per-chunk reduction. nu = sat(L - mu); magnitude and sign; outputs chunk (min1,min2,lane of min1) and sign parity (xor of nu<0).
module lay_reduce #(parameter W=16, MW=18, LW=22, IW=8) (
  input [W*LW-1:0] L, input [W*MW-1:0] mu, input [W-1:0] valid,
  output [MW-2:0] c1, c2, output [IW-1:0] cidx, output cpar);
  localparam MAG = MW-1;
  wire [W*MAG-1:0] mag; wire [W-1:0] neg;
  genvar k;
  generate for (k=0;k<W;k=k+1) begin : lane
    wire signed [LW:0] d = $signed(L[k*LW +: LW]) - $signed(mu[k*MW +: MW]);
    wire signed [LW:0] hi = (1<<(MW-1))-1, lo = -((1<<(MW-1))-1);
    wire signed [LW:0] s = (d > hi) ? hi : ((d < lo) ? lo : d);
    wire isneg = s[LW];
    wire [LW:0] a = isneg ? -s : s;
    assign neg[k] = valid[k] & isneg;
    assign mag[k*MAG +: MAG] = valid[k] ? a[MAG-1:0] : {MAG{1'b1}};
  end endgenerate
  m2tree #(W, MAG, IW, 0) T (mag, {W*MAG{1'b1}}, c1, c2, cidx);   // leaf: min2 = infinity
  assign cpar = ^neg;
endmodule

// Running merge across chunks of one check: state (min1,min2,idx,parity). 'first' starts a new check. cidx is the lane inside the chunk; chunk is the chunk number.
module lay_merge #(parameter MW=18, IW=8, CW=4) (
  input clk, input first, input [MW-2:0] c1, c2, input [IW-1:0] cidx, input [CW-1:0] chunk, input cpar,
  output reg [MW-2:0] r1, r2, output reg [IW+CW-1:0] ridx, output reg rpar);
  localparam MAG=MW-1;
  wire [MAG-1:0] INF = {MAG{1'b1}};
  wire [MAG-1:0] a1 = first ? INF : r1, a2 = first ? INF : r2;
  wire cwin = c1 < a1;
  wire [MAG-1:0] lose1 = cwin ? a1 : c1;
  wire [MAG-1:0] win2  = cwin ? c2 : a2;
  always @(posedge clk) begin
    r1 <= cwin ? c1 : a1;
    ridx <= cwin ? {chunk, cidx} : (first ? {IW+CW{1'b0}} : ridx);
    r2 <= (lose1 < win2) ? lose1 : win2;
    rpar <= (first ? 1'b0 : rpar) ^ cpar;
  end
endmodule

// Pass 2: apply. Given the final (min1,min2,idx,parity) of the check, recompute nu per lane and write back mu_new and L_new.
module lay_apply #(parameter W=16, MW=18, LW=22, IW=8, CW=4) (
  input [W*LW-1:0] L, input [W*MW-1:0] mu, input [W-1:0] valid, input synd,
  input [MW-2:0] m1, m2, input [IW+CW-1:0] midx, input mpar, input [CW-1:0] chunk,
  output [W*MW-1:0] mu_new, output [W*LW-1:0] L_new);
  localparam MAG = MW-1;
  genvar k;
  generate for (k=0;k<W;k=k+1) begin : lane
    wire signed [LW:0] d = $signed(L[k*LW +: LW]) - $signed(mu[k*MW +: MW]);
    wire signed [LW:0] hi = (1<<(MW-1))-1, lo = -((1<<(MW-1))-1);
    wire signed [LW:0] s = (d > hi) ? hi : ((d < lo) ? lo : d);
    wire isneg = s[LW];
    wire is_min = (midx == {chunk, k[IW-1:0]});
    wire [MAG-1:0] sel = is_min ? m2 : m1;
    wire [MAG+5:0] sc = (sel*28 + 16) >> 5;                      // alpha = 28/32
    wire [MAG-1:0] outm = (sc > {MAG{1'b1}}) ? {MAG{1'b1}} : sc[MAG-1:0];
    wire out_neg = synd ^ (mpar ^ isneg);                         // sign of all other nu's xor syndrome
    wire signed [MW-1:0] newm = out_neg ? -$signed({1'b0,outm}) : $signed({1'b0,outm});
    wire signed [LW+1:0] lsum = $signed(L[k*LW +: LW]) - $signed(mu[k*MW +: MW]) + newm;
    wire signed [LW+1:0] lhi = (1<<(LW-1))-1, llo = -((1<<(LW-1))-1);
    wire signed [LW+1:0] ls = (lsum > lhi) ? lhi : ((lsum < llo) ? llo : lsum);
    assign mu_new[k*MW +: MW] = valid[k] ? newm : mu[k*MW +: MW];
    assign L_new[k*LW +: LW]  = valid[k] ? ls[LW-1:0] : L[k*LW +: LW];
  end endgenerate
endmodule

module lay_tile_top #(parameter W=16) (
  input clk, input first, input [W*22-1:0] L, input [W*18-1:0] mu, input [W-1:0] valid, input synd, input [3:0] chunk, input pass2,
  output [W*18-1:0] mu_new, output [W*22-1:0] L_new);
  wire [16:0] c1, c2; wire [7:0] ci; wire cp;
  wire [16:0] r1, r2; wire [11:0] ridx; wire rp;
  lay_reduce #(W,18,22,8) R (L, mu, valid, c1, c2, ci, cp);
  lay_merge  #(18,8,4)    M (clk, first, c1, c2, ci, chunk, cp, r1, r2, ridx, rp);
  lay_apply  #(W,18,22,8,4) A (L, mu, valid, synd, r1, r2, ridx, rp, chunk, mu_new, L_new);
endmodule
