`ifdef RELAY_BP_SIM_ASSERT
`define RELAY_BP_ASSERT_FAIL(msg) $fatal(1,msg)
`else
`define RELAY_BP_ASSERT_FAIL(msg)
`endif
// Request-pipelined, single-read P=4 min-sum check-update controller. Drop-in for relay_bp_check_controller_p4 (same ports),
// same min-sum arithmetic and same mu values. Only the SCHEDULE and the number of fabric reads differ:
//  * pass 1 issues the nu reads back to back (the fabric answers one cycle later, in order) and keeps each chunk in a local buffer;
//  * pass 2 recomputes mu from the buffer and writes it, so nu is read from the fabric once instead of twice (costs MAX_CHUNKS*P*18 bits);
//  * row_start of check c+1 is row_end of check c (one pointer read per check, plus one at the start of the pass);
//  * the check finishes in the cycle its last mu write is accepted.
// Requires degree >= 1 and degree <= MAX_CHUNKS*P for every check. Verification-oriented, not synthesized.
module relay_bp_check_controller_p4_pipe #(
 parameter int CHECKS=12, EDGES=76, P=4, MAX_CHUNKS=(EDGES+P-1)/P,
 parameter int CW=(CHECKS<=1)?1:$clog2(CHECKS),
 parameter int PW=$clog2(EDGES+1)
)(
 input logic clk,rst,start,
 output logic busy,done,
 output logic req_valid,req_write,output logic[3:0]req_kind,
 output logic[P-1:0]req_mask,output logic[31:0]req_addr[0:P-1],
 output logic signed[21:0]req_wdata[0:P-1],input logic req_ready,
 input logic rsp_valid,input logic[3:0]rsp_kind,input logic[P-1:0]rsp_mask,
 input logic[31:0]rsp_addr[0:P-1],input logic signed[21:0]rsp_data[0:P-1],
 output logic[31:0]cycle_count,read_requests,response_count,mu_write_requests,wait_cycles,
 output logic[CW-1:0]debug_check,output logic[PW-1:0]debug_position,
 output logic[5:0]debug_state
);
 localparam K_CP=0,K_SYN=5,K_NU=8,K_MU=9;
 typedef enum logic[2:0]{IDLE,FIRST_REQ,FIRST_WAIT,RUN,DONE_S}state_t;
 state_t state;
 logic[CW-1:0]check_index;
 logic[PW-1:0]row_start,row_end,min1_edge;
 logic syndrome_bit,negative_parity;
 logic[18:0]min1,min2;
 logic i_cpe,i_syn,r_cpe,r_syn,p1_done,p2_valid;
 logic[15:0]rd_cnt,rsp_cnt,cmp_cnt,wr_cnt;
 logic fl_valid;logic[3:0]fl_kind;logic[15:0]fl_chunk;
 logic signed[17:0]nubuf[0:MAX_CHUNKS-1][0:P-1];logic[P-1:0]nubuf_mask[0:MAX_CHUNKS-1];
 logic[P-1:0]held_mask;logic signed[17:0]held_mu[0:P-1];logic[PW-1:0]p2_pos;
 integer lane,nq;
 logic[PW-1:0]position_rd;logic[P-1:0]chunk_mask;
 logic g_first,g_cpe,g_syn,g_nu,g_wr,wr_acc,do_cmp;
 logic[18:0]magnitude,selected_magnitude,m1,m2;logic[PW-1:0]me;logic np,outgoing_negative;

 always_comb begin
  nq=(row_end-row_start+P-1)/P;
  position_rd=row_start+rd_cnt*P;
  chunk_mask=0;for(lane=0;lane<P;lane=lane+1)if(position_rd+lane<row_end)chunk_mask[lane]=1;
  req_valid=0;req_write=0;req_kind=0;req_mask=0;g_first=0;g_cpe=0;g_syn=0;g_nu=0;g_wr=0;
  for(lane=0;lane<P;lane=lane+1)begin req_addr[lane]=0;req_wdata[lane]=0;end
  if(state==FIRST_REQ)begin req_valid=1;req_kind=K_CP;req_mask=1;req_addr[0]=0;g_first=1;end
  else if(state==RUN)begin
   if(p2_valid)begin req_valid=1;req_write=1;req_kind=K_MU;req_mask=held_mask;g_wr=1;
    for(lane=0;lane<P;lane=lane+1)begin req_addr[lane]=p2_pos+lane;req_wdata[lane]=held_mu[lane];end end
   else if(!i_cpe)begin req_valid=1;req_kind=K_CP;req_mask=1;req_addr[0]=check_index+1;g_cpe=1;end
   else if(!i_syn)begin req_valid=1;req_kind=K_SYN;req_mask=1;req_addr[0]=check_index;g_syn=1;end
   else if(r_cpe&&rd_cnt<nq)begin req_valid=1;req_kind=K_NU;req_mask=chunk_mask;g_nu=1;
    for(lane=0;lane<P;lane=lane+1)req_addr[lane]=position_rd+lane;end
  end
  wr_acc=req_valid&&req_ready&&g_wr;
  do_cmp=(state==RUN)&&p1_done&&(cmp_cnt<nq)&&(!p2_valid||wr_acc);
 end

 assign debug_check=check_index;assign debug_position=position_rd;assign debug_state={3'b0,state};
 always_ff @(posedge clk)begin
  if(rst)begin state<=IDLE;busy<=0;done<=0;cycle_count<=0;read_requests<=0;fl_valid<=0;fl_kind<=0;fl_chunk<=0;
   response_count<=0;mu_write_requests<=0;wait_cycles<=0;check_index<=0;row_start<=0;row_end<=0;min1<=19'h3ffff;min2<=19'h3ffff;min1_edge<=0;negative_parity<=0;
   syndrome_bit<=0;i_cpe<=0;i_syn<=0;r_cpe<=0;r_syn<=0;p1_done<=0;p2_valid<=0;rd_cnt<=0;rsp_cnt<=0;cmp_cnt<=0;wr_cnt<=0;end
  else begin
   done<=0;if(busy)cycle_count<=cycle_count+1;
   if(req_valid&&!req_ready)wait_cycles<=wait_cycles+1;
   if(req_valid&&req_ready&&!req_write)read_requests<=read_requests+1;
   if(req_valid&&req_ready&&req_write)mu_write_requests<=mu_write_requests+1;
   if(rsp_valid)response_count<=response_count+1;
   fl_valid<=req_valid&&req_ready&&!req_write;fl_kind<=req_kind;fl_chunk<=rd_cnt;
   case(state)
    IDLE:if(start)begin busy<=1;cycle_count<=0;read_requests<=0;response_count<=0;mu_write_requests<=0;wait_cycles<=0;check_index<=0;
      min1<=19'h3ffff;min2<=19'h3ffff;negative_parity<=0;i_cpe<=0;i_syn<=0;r_cpe<=0;r_syn<=0;p1_done<=0;p2_valid<=0;
      rd_cnt<=0;rsp_cnt<=0;cmp_cnt<=0;wr_cnt<=0;state<=FIRST_REQ;end
    FIRST_REQ:if(req_ready)state<=FIRST_WAIT;
    FIRST_WAIT:if(rsp_valid)begin
      if(rsp_kind!=K_CP||rsp_addr[0]!=0)`RELAY_BP_ASSERT_FAIL("first pointer response mismatch");
      row_start<=rsp_data[0][PW-1:0];min1_edge<=rsp_data[0][PW-1:0];state<=RUN;end
    RUN:begin
     if(rsp_valid)case(rsp_kind)
      K_CP:begin row_end<=rsp_data[0][PW-1:0];r_cpe<=1;
        if((rsp_data[0][PW-1:0]-row_start)<1||(rsp_data[0][PW-1:0]-row_start)>MAX_CHUNKS*P)`RELAY_BP_ASSERT_FAIL("check degree out of range");end
      K_SYN:begin syndrome_bit<=rsp_data[0][0];r_syn<=1;end
      K_NU:begin
       nubuf_mask[fl_chunk]<=rsp_mask;m1=min1;m2=min2;me=min1_edge;np=negative_parity;
       for(lane=0;lane<P;lane=lane+1)if(rsp_mask[lane])begin
        if(rsp_addr[lane]!=row_start+fl_chunk*P+lane)`RELAY_BP_ASSERT_FAIL("pass1 stale address");
        nubuf[fl_chunk][lane]<=rsp_data[lane][17:0];
        magnitude=rsp_data[lane][17] ? -$signed({rsp_data[lane][17],rsp_data[lane][17:0]}):{1'b0,rsp_data[lane][17:0]};
        np=np^rsp_data[lane][17];
        if(magnitude<m1)begin m2=m1;m1=magnitude;me=row_start+fl_chunk*P+lane;end
        else if(magnitude<m2)m2=magnitude;
       end
       min1<=m1;min2<=m2;min1_edge<=me;negative_parity<=np;rsp_cnt<=rsp_cnt+1;if(rsp_cnt+1==nq)p1_done<=1;
      end
      default:`RELAY_BP_ASSERT_FAIL("unexpected response kind");
     endcase
     if(req_valid&&req_ready)begin
      if(g_cpe)i_cpe<=1;if(g_syn)i_syn<=1;if(g_nu)rd_cnt<=rd_cnt+1;
      if(g_wr)begin wr_cnt<=wr_cnt+1;
       if(wr_cnt+1==nq)begin
        if(check_index==CHECKS-1)state<=DONE_S;
        else begin check_index<=check_index+1;row_start<=row_end;min1_edge<=row_end;min1<=19'h3ffff;min2<=19'h3ffff;negative_parity<=0;
         i_cpe<=0;i_syn<=0;r_cpe<=0;r_syn<=0;p1_done<=0;rd_cnt<=0;rsp_cnt<=0;cmp_cnt<=0;wr_cnt<=0;end
       end
      end
     end
     if(do_cmp)begin
      held_mask<=nubuf_mask[cmp_cnt];p2_pos<=row_start+cmp_cnt*P;p2_valid<=1;cmp_cnt<=cmp_cnt+1;
      for(lane=0;lane<P;lane=lane+1)if(nubuf_mask[cmp_cnt][lane])begin
       if(row_end-row_start==1)held_mu[lane]<=syndrome_bit ? -18'sd131071:18'sd131071;
       else begin selected_magnitude=(row_start+cmp_cnt*P+lane==min1_edge)?min2:min1;
        outgoing_negative=syndrome_bit^negative_parity^nubuf[cmp_cnt][lane][17];
        if(outgoing_negative)held_mu[lane]<=selected_magnitude>=131072 ? -18'sd131072:-$signed(selected_magnitude[17:0]);
        else held_mu[lane]<=selected_magnitude>131071 ? 18'sd131071:$signed(selected_magnitude[17:0]);
       end
      end
     end else if(wr_acc)p2_valid<=0;
    end
    DONE_S:begin busy<=0;done<=1;state<=IDLE;end
    default:state<=IDLE;
   endcase
  end
 end
endmodule
`undef RELAY_BP_ASSERT_FAIL
