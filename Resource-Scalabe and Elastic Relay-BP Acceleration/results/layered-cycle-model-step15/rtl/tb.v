`timescale 1ns/1ps
module tb;
  parameter W=16;
  reg clk=0; always #5 clk=~clk;
  reg first=0, synd=0, pass2=0; reg [3:0] chunk=0;
  reg [W*22-1:0] L; reg [W*18-1:0] mu; reg [W-1:0] valid;
  wire [W*18-1:0] mu_new; wire [W*22-1:0] L_new;
  lay_tile_top #(W) dut (clk, first, L, mu, valid, synd, chunk, pass2, mu_new, L_new);
  integer fd, r, t, d, s, k, c, nch, errs, checked;
  integer Lv [0:127]; integer Mv [0:127]; integer Em [0:127]; integer El [0:127];
  integer got;
  task load(input integer ch);
    integer j, idx;
    begin L=0; mu=0; valid=0;
      for (j=0;j<W;j=j+1) begin idx=ch*W+j;
        if (idx<d) begin valid[j]=1; L[j*22 +: 22]=Lv[idx]; mu[j*18 +: 18]=Mv[idx]; end
      end
    end
  endtask
  initial begin
    fd=$fopen("vectors.txt","r"); errs=0; checked=0;
    while (!$feof(fd)) begin
      r=$fscanf(fd,"%d %d",d,s); if (r!=2) begin $display("DONE checked=%0d errors=%0d",checked,errs); $finish; end
      synd=s;
      for (k=0;k<d;k=k+1) r=$fscanf(fd,"%d",Lv[k]);
      for (k=0;k<d;k=k+1) r=$fscanf(fd,"%d",Mv[k]);
      for (k=0;k<d;k=k+1) r=$fscanf(fd,"%d",Em[k]);
      for (k=0;k<d;k=k+1) r=$fscanf(fd,"%d",El[k]);
      nch=(d+W-1)/W;
      for (c=0;c<nch;c=c+1) begin load(c); chunk=c; first=(c==0); #1; @(posedge clk); #1; end
      first=0;
      for (c=0;c<nch;c=c+1) begin load(c); chunk=c; #2;
        for (k=0;k<W;k=k+1) if (c*W+k<d) begin
          got=$signed(mu_new[k*18 +: 18]); if (got!==Em[c*W+k]) begin errs=errs+1; if (errs<5) $display("MU mismatch d=%0d lane %0d got %0d exp %0d",d,c*W+k,got,Em[c*W+k]); end
          got=$signed(L_new[k*22 +: 22]);  if (got!==El[c*W+k]) begin errs=errs+1; if (errs<5) $display("L mismatch d=%0d lane %0d got %0d exp %0d",d,c*W+k,got,El[c*W+k]); end
          checked=checked+1;
        end
      end
    end
    $display("DONE checked=%0d errors=%0d",checked,errs); $finish;
  end
endmodule
