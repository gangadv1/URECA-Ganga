`timescale 1ns/1ps
// Differential test: original vs pipelined convergence controller on random graphs, decisions and syndromes.
// Compares converged, residual_weight, number of check_done events and a hash of every (check,predicted,expected,mismatch) trace.
module tb_diff_convergence_controller_p4;
 localparam C=24,V=40,E=256,P=4,CASES=400;
 logic clk=0,rst=1,start=0,cfg_we=0;logic[3:0]cfg_kind;logic[31:0]cfg_addr;logic signed[31:0]cfg_data;
 logic busyA,doneA,convA,busyB,doneB,convB;logic[31:0]resA,resB;
 logic rvA,rwA,rrA,svA,rvB,rwB,rrB,svB;logic[3:0]rkA,skA,rkB,skB,rmA,smA,rmB,smB;
 logic[31:0]raA[0:3],saA[0:3],raB[0:3],saB[0:3];logic signed[21:0]rwdA[0:3],sdA[0:3],rwdB[0:3],sdB[0:3];
 logic cdA,cdB;logic[4:0]tcA,tcB;logic tpA,teA,tmA,tpB,teB,tmB;
 logic[31:0]cycA,cycB,a0,a1,a2,a3,a4,b0,b1,b2,b3,b4,y0,y1,y2,y3;
 integer cp[0:C],seed,cs,c,e,v,d,fail,sumA,sumB,evA,evB;logic[63:0]hA,hB;
 logic finA=0,finB=0;
 always #5 clk=~clk;
 always @(posedge clk)begin if(start)begin finA<=0;finB<=0;end else begin if(doneA)finA<=1;if(doneB)finB<=1;end end
 always @(posedge clk)begin if(start)begin hA<=0;hB<=0;evA<=0;evB<=0;end else begin
  if(cdA)begin hA<=hA*64'd1000003+{tcA,tpA,teA,tmA};evA<=evA+1;end
  if(cdB)begin hB<=hB*64'd1000003+{tcB,tpB,teB,tmB};evB<=evB+1;end end end
 relay_bp_response_memory #(.C(C),.V(V),.E(E),.STALL_PERIOD(3)) memA(.clk,.cfg_we,.cfg_kind,.cfg_addr,.cfg_data,.req_valid(rvA),.req_write(rwA),.req_kind(rkA),.req_mask(rmA),.req_addr(raA),.req_wdata(rwdA),.req_ready(rrA),.rsp_valid(svA),.rsp_kind(skA),.rsp_mask(smA),.rsp_addr(saA),.rsp_data(sdA),.read_conflicts(y0),.write_conflicts(y1));
 relay_bp_response_memory #(.C(C),.V(V),.E(E),.STALL_PERIOD(5)) memB(.clk,.cfg_we,.cfg_kind,.cfg_addr,.cfg_data,.req_valid(rvB),.req_write(rwB),.req_kind(rkB),.req_mask(rmB),.req_addr(raB),.req_wdata(rwdB),.req_ready(rrB),.rsp_valid(svB),.rsp_kind(skB),.rsp_mask(smB),.rsp_addr(saB),.rsp_data(sdB),.read_conflicts(y2),.write_conflicts(y3));
 relay_bp_convergence_controller_p4 #(.CHECKS(C),.VARIABLES(V),.EDGES(E)) dutA(.clk,.rst,.start,.busy(busyA),.done(doneA),.converged(convA),.residual_weight(resA),.req_valid(rvA),.req_write(rwA),.req_kind(rkA),.req_mask(rmA),.req_addr(raA),.req_wdata(rwdA),.req_ready(rrA),.rsp_valid(svA),.rsp_kind(skA),.rsp_mask(smA),.rsp_addr(saA),.rsp_data(sdA),.check_done(cdA),.trace_check(tcA),.trace_predicted(tpA),.trace_expected(teA),.trace_mismatch(tmA),.cycle_count(cycA),.read_requests(a0),.response_count(a1),.wait_cycles(a2),.decision_conflicts(a3),.retry_subsets(a4));
 relay_bp_convergence_controller_p4_pipe #(.CHECKS(C),.VARIABLES(V),.EDGES(E)) dutB(.clk,.rst,.start,.busy(busyB),.done(doneB),.converged(convB),.residual_weight(resB),.req_valid(rvB),.req_write(rwB),.req_kind(rkB),.req_mask(rmB),.req_addr(raB),.req_wdata(rwdB),.req_ready(rrB),.rsp_valid(svB),.rsp_kind(skB),.rsp_mask(smB),.rsp_addr(saB),.rsp_data(sdB),.check_done(cdB),.trace_check(tcB),.trace_predicted(tpB),.trace_expected(teB),.trace_mismatch(tmB),.cycle_count(cycB),.read_requests(b0),.response_count(b1),.wait_cycles(b2),.decision_conflicts(b3),.retry_subsets(b4));
 task cfg_write(input integer k,input integer a,input integer dd);begin @(negedge clk);cfg_kind=k;cfg_addr=a;cfg_data=dd;cfg_we=1;@(negedge clk);cfg_we=0;end endtask
 initial begin
  fail=0;sumA=0;sumB=0;
  repeat(2)@(posedge clk);#1 rst=0;
  for(cs=0;cs<CASES;cs=cs+1)begin
   cp[0]=0;for(c=0;c<C;c=c+1)begin d=(cs%5==0)?1+$urandom%3:1+$urandom%12;if(cp[c]+d>E)d=1;cp[c+1]=cp[c]+d;end
   for(c=0;c<=C;c=c+1)cfg_write(0,c,cp[c]);
   for(e=0;e<cp[C];e=e+1)cfg_write(1,e,(cs%4==0)?($urandom%4)*4+($urandom%2):$urandom%V);
   for(v=0;v<V;v=v+1)cfg_write(11,v,($urandom%8==0));
   for(c=0;c<C;c=c+1)cfg_write(5,c,$urandom%2);
   @(negedge clk);start=1;@(negedge clk);start=0;
   wait(finA&&finB);#1;repeat(3)@(posedge clk);
   sumA=sumA+cycA;sumB=sumB+cycB;
   if(convA!==convB||resA!==resB||evA!==evB||hA!==hB||evA!==C)begin fail=fail+1;if(fail<6)$display("MISMATCH case=%0d conv=%0d/%0d residual=%0d/%0d events=%0d/%0d hash=%0h/%0h",cs,convA,convB,resA,resB,evA,evB,hA,hB);end
  end
  $display("DIFF_CONV_RESULT cases=%0d fail=%0d orig_cycles=%0d pipe_cycles=%0d",CASES,fail,sumA,sumB);
  if(fail)$fatal(1,"differential mismatch");$finish;
 end
endmodule
