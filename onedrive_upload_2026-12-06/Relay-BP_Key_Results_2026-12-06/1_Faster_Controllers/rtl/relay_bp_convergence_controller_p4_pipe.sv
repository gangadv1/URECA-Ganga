`ifdef RELAY_BP_SIM_ASSERT
`define RELAY_BP_ASSERT_FAIL(msg) $fatal(1,msg)
`else
`define RELAY_BP_ASSERT_FAIL(msg)
`endif
// Request-pipelined P=4 sparse H*decision convergence controller. Drop-in for relay_bp_convergence_controller_p4 (same ports),
// same parity/residual/converged results and same per-check trace values. Only the SCHEDULE differs:
//  * edge-metadata reads are issued back to back and buffered in a 4-row ring; decision gathers (bank subsets on consecutive cycles)
//    for chunk k overlap the metadata read of chunk k+1;
//  * row_start of check c+1 is row_end of check c (one pointer read per check, plus one at the start of the pass);
//  * the check finishes in the cycle its last decision response arrives.
// Requires degree >= 1 for every check. Verification-oriented, not synthesized.
module relay_bp_convergence_controller_p4_pipe #(
 parameter int CHECKS=12,VARIABLES=20,EDGES=76,P=4,
 parameter int CW=(CHECKS<=1)?1:$clog2(CHECKS),VW=(VARIABLES<=1)?1:$clog2(VARIABLES),PW=$clog2(EDGES+1)
)(input logic clk,rst,start,
 output logic busy,done,converged,output logic[31:0]residual_weight,
 output logic req_valid,req_write,output logic[3:0]req_kind,output logic[P-1:0]req_mask,
 output logic[31:0]req_addr[0:P-1],output logic signed[21:0]req_wdata[0:P-1],input logic req_ready,
 input logic rsp_valid,input logic[3:0]rsp_kind,input logic[P-1:0]rsp_mask,
 input logic[31:0]rsp_addr[0:P-1],input logic signed[21:0]rsp_data[0:P-1],
 output logic check_done,output logic[CW-1:0]trace_check,output logic trace_predicted,trace_expected,trace_mismatch,
 output logic[31:0]cycle_count,read_requests,response_count,wait_cycles,decision_conflicts,retry_subsets
);
 localparam K_CP=0,K_EV=1,K_SYN=5,K_DEC=11;
 typedef enum logic[2:0]{IDLE,FIRST_REQ,FIRST_WAIT,RUN,DONE_S}state_t;
 state_t state;
 logic[CW-1:0]check_index;logic[PW-1:0]row_start,row_end;
 logic syndrome_bit,parity,i_cpe,i_syn,r_cpe,r_syn;
 logic[15:0]ev_cnt,dc_cnt;
 logic[VW-1:0]fault_cache[0:3][0:P-1];logic[P-1:0]pend[0:3];logic rowvalid[0:3];
 logic fl_valid;logic[3:0]fl_kind;logic[15:0]fl_chunk;
 integer lane,b,nq;logic[1:0]drow,erow;logic[PW-1:0]position_ev;logic[P-1:0]chunk_mask,sel,seen;
 logic g_first,g_cpe,g_syn,g_ev,g_dec,have_dec,resp_par,all_issued,last_rsp,mism;logic[31:0]resid_next;
 always_comb begin
  nq=(row_end-row_start+P-1)/P;
  drow=dc_cnt[1:0];erow=ev_cnt[1:0];position_ev=row_start+ev_cnt*P;
  chunk_mask=0;for(lane=0;lane<P;lane=lane+1)if(position_ev+lane<row_end)chunk_mask[lane]=1;
  have_dec=(dc_cnt<nq)&&rowvalid[drow]&&(pend[drow]!=0);
  sel=0;seen=0;for(lane=0;lane<P;lane=lane+1)if(have_dec&&pend[drow][lane])begin b=fault_cache[drow][lane]%P;if(!seen[b])begin sel[lane]=1;seen[b]=1;end end
  req_valid=0;req_write=0;req_kind=0;req_mask=0;g_first=0;g_cpe=0;g_syn=0;g_ev=0;g_dec=0;
  for(lane=0;lane<P;lane=lane+1)begin req_addr[lane]=0;req_wdata[lane]=0;end
  if(state==FIRST_REQ)begin req_valid=1;req_kind=K_CP;req_mask=1;req_addr[0]=0;g_first=1;end
  else if(state==RUN)begin
   if(have_dec)begin req_valid=1;req_kind=K_DEC;req_mask=sel;g_dec=1;for(lane=0;lane<P;lane=lane+1)req_addr[lane]=fault_cache[drow][lane];end
   else if(!i_cpe)begin req_valid=1;req_kind=K_CP;req_mask=1;req_addr[0]=check_index+1;g_cpe=1;end
   else if(!i_syn)begin req_valid=1;req_kind=K_SYN;req_mask=1;req_addr[0]=check_index;g_syn=1;end
   else if(r_cpe&&ev_cnt<nq&&(ev_cnt-dc_cnt)<4)begin req_valid=1;req_kind=K_EV;req_mask=chunk_mask;g_ev=1;
    for(lane=0;lane<P;lane=lane+1)req_addr[lane]=position_ev+lane;end
  end
  resp_par=0;for(lane=0;lane<P;lane=lane+1)if(rsp_mask[lane])resp_par=resp_par^rsp_data[lane][0];
  all_issued=r_cpe&&(dc_cnt==nq)&&(ev_cnt==nq);
  last_rsp=(state==RUN)&&rsp_valid&&(rsp_kind==K_DEC)&&all_issued;
  mism=(parity^resp_par)^syndrome_bit;resid_next=residual_weight+(mism?1:0);
 end
 always_ff @(posedge clk)begin
  if(rst)begin state<=IDLE;busy<=0;done<=0;converged<=0;residual_weight<=0;check_done<=0;fl_valid<=0;fl_kind<=0;fl_chunk<=0;
   cycle_count<=0;read_requests<=0;response_count<=0;wait_cycles<=0;decision_conflicts<=0;retry_subsets<=0;
   check_index<=0;row_start<=0;row_end<=0;syndrome_bit<=0;parity<=0;i_cpe<=0;i_syn<=0;r_cpe<=0;r_syn<=0;ev_cnt<=0;dc_cnt<=0;
   for(lane=0;lane<4;lane=lane+1)begin pend[lane]<=0;rowvalid[lane]<=0;end end
  else begin
   done<=0;check_done<=0;if(busy)cycle_count<=cycle_count+1;
   if(req_valid&&!req_ready)wait_cycles<=wait_cycles+1;
   if(req_valid&&req_ready)read_requests<=read_requests+1;if(rsp_valid)response_count<=response_count+1;
   fl_valid<=req_valid&&req_ready&&!req_write;fl_kind<=req_kind;fl_chunk<=ev_cnt;
   case(state)
    IDLE:if(start)begin busy<=1;converged<=0;residual_weight<=0;cycle_count<=0;read_requests<=0;response_count<=0;
     wait_cycles<=0;decision_conflicts<=0;retry_subsets<=0;check_index<=0;parity<=0;i_cpe<=0;i_syn<=0;r_cpe<=0;r_syn<=0;ev_cnt<=0;dc_cnt<=0;
     for(lane=0;lane<4;lane=lane+1)begin pend[lane]<=0;rowvalid[lane]<=0;end state<=FIRST_REQ;end
    FIRST_REQ:if(req_ready)state<=FIRST_WAIT;
    FIRST_WAIT:if(rsp_valid)begin
     if(rsp_kind!=K_CP||rsp_addr[0]!=0)`RELAY_BP_ASSERT_FAIL("first pointer response mismatch");
     row_start<=rsp_data[0][PW-1:0];state<=RUN;end
    RUN:begin
     if(rsp_valid)case(rsp_kind)
      K_CP:begin row_end<=rsp_data[0][PW-1:0];r_cpe<=1;
       if((rsp_data[0][PW-1:0]-row_start)<1)`RELAY_BP_ASSERT_FAIL("check degree must be >= 1");end
      K_SYN:begin syndrome_bit<=rsp_data[0][0];r_syn<=1;end
      K_EV:begin
       for(lane=0;lane<P;lane=lane+1)if(rsp_mask[lane])begin
        if(rsp_addr[lane]!=row_start+fl_chunk*P+lane)`RELAY_BP_ASSERT_FAIL("edge metadata address mismatch");
        fault_cache[fl_chunk[1:0]][lane]<=rsp_data[lane][VW-1:0];end
       pend[fl_chunk[1:0]]<=rsp_mask;rowvalid[fl_chunk[1:0]]<=1;end
      K_DEC:begin parity<=parity^resp_par;end
      default:`RELAY_BP_ASSERT_FAIL("unexpected response kind");
     endcase
     if(req_valid&&req_ready)begin
      if(g_cpe)i_cpe<=1;if(g_syn)i_syn<=1;if(g_ev)ev_cnt<=ev_cnt+1;
      if(g_dec)begin pend[drow]<=pend[drow]&~sel;if(sel!=pend[drow])begin decision_conflicts<=decision_conflicts+1;retry_subsets<=retry_subsets+1;end
       if((pend[drow]&~sel)==0)begin rowvalid[drow]<=0;dc_cnt<=dc_cnt+1;end end
     end
     if(last_rsp)begin
      check_done<=1;trace_check<=check_index;trace_predicted<=parity^resp_par;trace_expected<=syndrome_bit;trace_mismatch<=mism;
      residual_weight<=resid_next;
      if(check_index==CHECKS-1)begin converged<=(resid_next==0);state<=DONE_S;end
      else begin check_index<=check_index+1;row_start<=row_end;parity<=0;i_cpe<=0;i_syn<=0;r_cpe<=0;r_syn<=0;ev_cnt<=0;dc_cnt<=0;end
     end
    end
    DONE_S:begin busy<=0;done<=1;state<=IDLE;end
    default:state<=IDLE;
   endcase
  end
 end
endmodule
`undef RELAY_BP_ASSERT_FAIL
