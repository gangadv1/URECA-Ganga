`timescale 1ns/1ps
// Differential test: original check controller vs pipelined check controller on random graphs/messages.
// Covers degree 1..12, tied and zero magnitudes, saturated messages, random syndromes, different memory stall patterns.
module tb_diff_check_controller_p4;
 localparam C=24,E=256,P=4,CASES=400;
 logic clk=0,rst=1,start=0,cfg_we=0;logic[3:0]cfg_kind;logic[31:0]cfg_addr;logic signed[31:0]cfg_data;
 logic busyA,doneA,busyB,doneB;
 logic rvA,rwA,rrA,svA,rvB,rwB,rrB,svB;logic[3:0]rkA,skA,rkB,skB,rmA,smA,rmB,smB;
 logic[31:0]raA[0:3],saA[0:3],raB[0:3],saB[0:3];logic signed[21:0]rwdA[0:3],sdA[0:3],rwdB[0:3],sdB[0:3];
 logic[31:0]cycA,cycB,x0,x1,x2,x3,x4,x5,x6,x7,x8,x9,y0,y1;
 logic[3:0]dc0,dc1;logic[6:0]dp0,dp1;logic[5:0]ds0,ds1;
 integer cp[0:C],seed,cs,c,e,d,fail,mode,sumcyc_a,sumcyc_b,degmin,degmax;
 always #5 clk=~clk;
 logic finA=0,finB=0;
 always @(posedge clk)begin if(start)begin finA<=0;finB<=0;end else begin if(doneA)finA<=1;if(doneB)finB<=1;end end
 relay_bp_response_memory #(.C(C),.V(4),.E(E),.STALL_PERIOD(3)) memA(.clk,.cfg_we,.cfg_kind,.cfg_addr,.cfg_data,.req_valid(rvA),.req_write(rwA),.req_kind(rkA),.req_mask(rmA),.req_addr(raA),.req_wdata(rwdA),.req_ready(rrA),.rsp_valid(svA),.rsp_kind(skA),.rsp_mask(smA),.rsp_addr(saA),.rsp_data(sdA),.read_conflicts(y0),.write_conflicts(y1));
 relay_bp_response_memory #(.C(C),.V(4),.E(E),.STALL_PERIOD(5)) memB(.clk,.cfg_we,.cfg_kind,.cfg_addr,.cfg_data,.req_valid(rvB),.req_write(rwB),.req_kind(rkB),.req_mask(rmB),.req_addr(raB),.req_wdata(rwdB),.req_ready(rrB),.rsp_valid(svB),.rsp_kind(skB),.rsp_mask(smB),.rsp_addr(saB),.rsp_data(sdB),.read_conflicts(x8),.write_conflicts(x9));
 relay_bp_check_controller_p4 #(.CHECKS(C),.EDGES(E)) dutA(.clk,.rst,.start,.busy(busyA),.done(doneA),.req_valid(rvA),.req_write(rwA),.req_kind(rkA),.req_mask(rmA),.req_addr(raA),.req_wdata(rwdA),.req_ready(rrA),.rsp_valid(svA),.rsp_kind(skA),.rsp_mask(smA),.rsp_addr(saA),.rsp_data(sdA),.cycle_count(cycA),.read_requests(x0),.response_count(x1),.mu_write_requests(x2),.wait_cycles(x3),.debug_check(dc0),.debug_position(dp0),.debug_state(ds0));
 relay_bp_check_controller_p4_pipe #(.CHECKS(C),.EDGES(E),.MAX_CHUNKS(4)) dutB(.clk,.rst,.start,.busy(busyB),.done(doneB),.req_valid(rvB),.req_write(rwB),.req_kind(rkB),.req_mask(rmB),.req_addr(raB),.req_wdata(rwdB),.req_ready(rrB),.rsp_valid(svB),.rsp_kind(skB),.rsp_mask(smB),.rsp_addr(saB),.rsp_data(sdB),.cycle_count(cycB),.read_requests(x4),.response_count(x5),.mu_write_requests(x6),.wait_cycles(x7),.debug_check(dc1),.debug_position(dp1),.debug_state(ds1));
 task cfg_write(input integer k,input integer a,input integer dd);begin @(negedge clk);cfg_kind=k;cfg_addr=a;cfg_data=dd;cfg_we=1;@(negedge clk);cfg_we=0;end endtask
 function integer rnd_nu(input integer m);integer r;begin r=$urandom%10;
  case(m)
   0:rnd_nu=$urandom_range(0,40)-20;
   1:rnd_nu=(r<3)?0:(r<5)?131071:(r<7)?-131072:(r<8)?5:-5;
   2:rnd_nu=$urandom_range(0,262143)-131072;
   default:rnd_nu=(r<5)?7:-7;
  endcase end endfunction
 initial begin
  fail=0;sumcyc_a=0;sumcyc_b=0;degmin=99;degmax=0;
  repeat(2)@(posedge clk);#1 rst=0;
  for(cs=0;cs<CASES;cs=cs+1)begin
   cp[0]=0;for(c=0;c<C;c=c+1)begin d=(cs%5==0)?1+$urandom%3:1+$urandom%12;if(cp[c]+d>E)d=1;cp[c+1]=cp[c]+d;if(d<degmin)degmin=d;if(d>degmax)degmax=d;end
   mode=cs%4;
   for(c=0;c<=C;c=c+1)cfg_write(0,c,cp[c]);
   for(c=0;c<C;c=c+1)cfg_write(5,c,$urandom%2);
   for(e=0;e<cp[C];e=e+1)cfg_write(8,e,rnd_nu(mode));
   @(negedge clk);start=1;@(negedge clk);start=0;
   wait(finA&&finB);#1;
   sumcyc_a=sumcyc_a+cycA;sumcyc_b=sumcyc_b+cycB;
   for(e=0;e<cp[C];e=e+1)if($signed(memA.mu[e])!==$signed(memB.mu[e]))begin fail=fail+1;if(fail<6)$display("MISMATCH case=%0d edge=%0d orig=%0d pipe=%0d",cs,e,$signed(memA.mu[e]),$signed(memB.mu[e]));end
   repeat(3)@(posedge clk);
  end
  $display("DIFF_CHECK_RESULT cases=%0d fail=%0d orig_cycles=%0d pipe_cycles=%0d degree_range=%0d..%0d",CASES,fail,sumcyc_a,sumcyc_b,degmin,degmax);
  if(fail)$fatal(1,"differential mismatch");$finish;
 end
endmodule
