`ifdef RELAY_BP_SIM_ASSERT
`define RELAY_BP_ASSERT_FAIL(msg) $fatal(1,msg)
`else
`define RELAY_BP_ASSERT_FAIL(msg)
`endif
// Request-pipelined P=4 variable-update controller, degree <= MAX_DEGREE (<= 12). Drop-in for relay_bp_variable_controller_p4:
// same ports, same arithmetic and accumulation order, same memory writes. Only the SCHEDULE differs.
//  * one fabric request per cycle, issued without waiting for earlier responses (the fabric answers exactly one cycle later, in order);
//  * row_start of fault v+1 is row_end of fault v, so one pointer read per fault (the first fault also reads pointer 0);
//  * bank subsets of a gather/scatter are issued on consecutive cycles (the pending mask is updated at issue);
//  * the next chunk's permutation read overlaps the current chunk's mu gather;
//  * the fault completes in the cycle its last nu write is accepted.
// Requires degree >= 1 for every fault. Verification-oriented, not synthesized.
module relay_bp_variable_controller_p4_pipe #(
 parameter int VARIABLES=20,EDGES=76,P=4,MAX_DEGREE=9,
 parameter int VW=(VARIABLES<=1)?1:$clog2(VARIABLES),EW=(EDGES<=1)?1:$clog2(EDGES),PW=$clog2(EDGES+1)
)(input logic clk,rst,start,input logic[31:0]gamma_base,
 output logic busy,done,
 output logic req_valid,req_write,output logic[3:0]req_kind,output logic[P-1:0]req_mask,
 output logic[31:0]req_addr[0:P-1],output logic signed[21:0]req_wdata[0:P-1],input logic req_ready,
 input logic rsp_valid,input logic[3:0]rsp_kind,input logic[P-1:0]rsp_mask,
 input logic[31:0]rsp_addr[0:P-1],input logic signed[21:0]rsp_data[0:P-1],
 output logic variable_done,output logic[VW-1:0]trace_variable,
 output logic signed[17:0]trace_bias,trace_marginal,output logic signed[21:0]trace_sum,
 output logic trace_decision,output logic signed[17:0]trace_weight_contribution,
 output logic signed[31:0]candidate_weight,
 output logic[31:0]cycle_count,read_requests,response_count,write_requests,wait_cycles,
 output logic[31:0]mu_conflicts,nu_conflicts,retry_subsets
);
 localparam K_VP=2,K_VE=3,K_PRIOR=4,K_GAMMA=6,K_NU=8,K_MU=9,K_MARG=10,K_DEC=11;
 localparam int NCH=(MAX_DEGREE+P-1)/P,CACHE=NCH*P;
 typedef enum logic[2:0]{IDLE,FIRST_REQ,FIRST_WAIT,RUN,DONE_S}state_t;
 state_t state;
 logic[VW-1:0]variable_index;logic[PW-1:0]row_start,row_end;logic[3:0]degree;
 logic i_vpe,i_pr,i_mg,i_gm,r_vpe,r_pr,r_mg,r_gm,computed,mw_i,dw_i;
 logic[2:0]perm_cnt;logic[NCH-1:0]perm_valid;logic[P-1:0]mu_pend[0:NCH-1],nu_pend[0:NCH-1];
 logic fl_valid;logic[3:0]fl_kind;logic[2:0]fl_chunk;
 logic[EW-1:0]edge_cache[0:CACHE-1];logic signed[17:0]mu_cache[0:CACHE-1],nu_cache[0:CACHE-1];
 logic signed[17:0]prior_cache,previous_cache,bias_value,marginal_value;logic signed[4:0]gamma_cache;logic signed[21:0]sum_mu;
 logic decision_value,bias_saturated;logic signed[22:0]wide;logic signed[18:0]nu_wide;
 integer lane,kc,lf,kf,b,kmu,knu,nch;logic[P-1:0]rem_nu;logic have_mu,have_nu,mu_all_issued,do_compute,last_nu;
 logic[P-1:0]sel_mu,sel_nu,perm_mask,seen;
 logic g_first,g_perm,g_mu,g_vpe,g_pr,g_mg,g_gm,g_mw,g_dw,g_nu;
 relay_bp_bias18 bias_u(.physical_prior(prior_cache),.previous_marginal(previous_cache),
  .gamma_q(gamma_cache),.bias(bias_value),.saturated(bias_saturated));
 function automatic signed[17:0]sat18(input signed[22:0]x);if(x>131071)sat18=131071;else if(x< -131072)sat18=-131072;else sat18=x[17:0];endfunction

 always_comb begin
  nch=(degree+P-1)/P;
  perm_mask=0;for(lane=0;lane<P;lane=lane+1)if(row_start+perm_cnt*P+lane<row_end)perm_mask[lane]=1;
  have_mu=0;kmu=0;sel_mu=0;seen=0;
  for(kc=0;kc<NCH;kc=kc+1)if(!have_mu&&kc<nch&&perm_valid[kc]&&mu_pend[kc]!=0)begin have_mu=1;kmu=kc;end
  for(lane=0;lane<P;lane=lane+1)if(have_mu&&mu_pend[kmu][lane])begin
   b=edge_cache[kmu*P+lane]%P;if(!seen[b])begin sel_mu[lane]=1;seen[b]=1;end end
  have_nu=0;knu=0;sel_nu=0;
  for(kc=0;kc<NCH;kc=kc+1)if(!have_nu&&nu_pend[kc]!=0)begin have_nu=1;knu=kc;end
  for(lane=0;lane<P;lane=lane+1)seen[lane]=0;
  for(lane=0;lane<P;lane=lane+1)if(have_nu&&nu_pend[knu][lane])begin
   b=edge_cache[knu*P+lane]%P;if(!seen[b])begin sel_nu[lane]=1;seen[b]=1;end end
  rem_nu=0;for(kc=0;kc<NCH;kc=kc+1)rem_nu=rem_nu|(nu_pend[kc]&~((kc==knu)?sel_nu:{P{1'b0}}));
  last_nu=have_nu&&(rem_nu==0);
  mu_all_issued=1;for(kc=0;kc<NCH;kc=kc+1)if(kc<nch&&(!perm_valid[kc]||mu_pend[kc]!=0))mu_all_issued=0;
  do_compute=(state==RUN)&&!computed&&r_vpe&&r_pr&&r_mg&&r_gm&&mu_all_issued&&!(fl_valid&&fl_kind==K_MU);
  req_valid=0;req_write=0;req_kind=0;req_mask=0;
  g_first=0;g_perm=0;g_mu=0;g_vpe=0;g_pr=0;g_mg=0;g_gm=0;g_mw=0;g_dw=0;g_nu=0;
  for(lane=0;lane<P;lane=lane+1)begin req_addr[lane]=0;req_wdata[lane]=0;end
  if(state==FIRST_REQ)begin req_valid=1;req_kind=K_VP;req_mask=1;req_addr[0]=0;g_first=1;end
  else if(state==RUN)begin
   if(computed)begin
    if(!mw_i)begin req_valid=1;req_write=1;req_kind=K_MARG;req_mask=1;req_addr[0]=variable_index;req_wdata[0]=marginal_value;g_mw=1;end
    else if(!dw_i)begin req_valid=1;req_write=1;req_kind=K_DEC;req_mask=1;req_addr[0]=variable_index;req_wdata[0]=decision_value;g_dw=1;end
    else if(have_nu)begin req_valid=1;req_write=1;req_kind=K_NU;req_mask=sel_nu;g_nu=1;
     for(lane=0;lane<P;lane=lane+1)begin req_addr[lane]=edge_cache[knu*P+lane];req_wdata[lane]=nu_cache[knu*P+lane];end end
   end else begin
    if(r_vpe&&perm_cnt<nch)begin req_valid=1;req_kind=K_VE;req_mask=perm_mask;g_perm=1;
     for(lane=0;lane<P;lane=lane+1)req_addr[lane]=row_start+perm_cnt*P+lane;end
    else if(have_mu)begin req_valid=1;req_kind=K_MU;req_mask=sel_mu;g_mu=1;
     for(lane=0;lane<P;lane=lane+1)req_addr[lane]=edge_cache[kmu*P+lane];end
    else if(!i_vpe)begin req_valid=1;req_kind=K_VP;req_mask=1;req_addr[0]=variable_index+1;g_vpe=1;end
    else if(!i_pr)begin req_valid=1;req_kind=K_PRIOR;req_mask=1;req_addr[0]=variable_index;g_pr=1;end
    else if(!i_mg)begin req_valid=1;req_kind=K_MARG;req_mask=1;req_addr[0]=variable_index;g_mg=1;end
    else if(!i_gm)begin req_valid=1;req_kind=K_GAMMA;req_mask=1;req_addr[0]=gamma_base+variable_index;g_gm=1;end
   end
  end
 end

 task automatic new_variable;begin
  i_vpe<=0;i_pr<=0;i_mg<=0;i_gm<=0;r_vpe<=0;r_pr<=0;r_mg<=0;r_gm<=0;computed<=0;mw_i<=0;dw_i<=0;
  perm_cnt<=0;perm_valid<=0;sum_mu<=0;for(kf=0;kf<NCH;kf=kf+1)begin mu_pend[kf]<=0;nu_pend[kf]<=0;end
 end endtask

 always_ff @(posedge clk)begin
  if(rst)begin state<=IDLE;busy<=0;done<=0;variable_done<=0;cycle_count<=0;candidate_weight<=0;fl_valid<=0;fl_kind<=0;fl_chunk<=0;
   read_requests<=0;response_count<=0;write_requests<=0;wait_cycles<=0;mu_conflicts<=0;nu_conflicts<=0;retry_subsets<=0;
   variable_index<=0;row_start<=0;row_end<=0;degree<=0;new_variable();end
  else begin
   done<=0;variable_done<=0;if(busy)cycle_count<=cycle_count+1;
   if(req_valid&&!req_ready)wait_cycles<=wait_cycles+1;
   if(req_valid&&req_ready&&!req_write)read_requests<=read_requests+1;
   if(req_valid&&req_ready&&req_write)write_requests<=write_requests+1;
   if(rsp_valid)response_count<=response_count+1;
   fl_valid<=req_valid&&req_ready&&!req_write;fl_kind<=req_kind;fl_chunk<=g_perm?perm_cnt:kmu;
   case(state)
    IDLE:if(start)begin busy<=1;cycle_count<=0;candidate_weight<=0;read_requests<=0;response_count<=0;
     write_requests<=0;wait_cycles<=0;mu_conflicts<=0;nu_conflicts<=0;retry_subsets<=0;variable_index<=0;new_variable();state<=FIRST_REQ;end
    FIRST_REQ:if(req_ready)state<=FIRST_WAIT;
    FIRST_WAIT:if(rsp_valid)begin
     if(rsp_kind!=K_VP||rsp_addr[0]!=0)`RELAY_BP_ASSERT_FAIL("first pointer response mismatch");
     row_start<=rsp_data[0][PW-1:0];state<=RUN;end
    RUN:begin
     if(rsp_valid)case(rsp_kind)
      K_VP:begin row_end<=rsp_data[0][PW-1:0];degree<=rsp_data[0]-row_start;r_vpe<=1;end
      K_PRIOR:begin prior_cache<=rsp_data[0];r_pr<=1;end
      K_MARG:begin previous_cache<=rsp_data[0];r_mg<=1;end
      K_GAMMA:begin gamma_cache<=rsp_data[0][4:0];r_gm<=1;end
      K_VE:begin
       for(lf=0;lf<P;lf=lf+1)if(rsp_mask[lf])begin
        if(rsp_addr[lf]!=row_start+fl_chunk*P+lf)`RELAY_BP_ASSERT_FAIL("stale permutation response");
        edge_cache[fl_chunk*P+lf]<=rsp_data[lf][EW-1:0];end
       perm_valid[fl_chunk]<=1;mu_pend[fl_chunk]<=rsp_mask;end
      K_MU:begin
       wide=$signed(sum_mu);
       for(lf=0;lf<P;lf=lf+1)if(rsp_mask[lf])begin
        if(rsp_addr[lf]!=edge_cache[fl_chunk*P+lf])`RELAY_BP_ASSERT_FAIL("mu gather address mismatch");
        mu_cache[fl_chunk*P+lf]<=rsp_data[lf][17:0];wide=wide+$signed(rsp_data[lf][17:0]);end
       if(wide>2097151)sum_mu<=2097151;else if(wide< -2097152)sum_mu<=-2097152;else sum_mu<=wide[21:0];end
      default:`RELAY_BP_ASSERT_FAIL("unexpected response kind");
     endcase
     if(req_valid&&req_ready)begin
      if(g_vpe)i_vpe<=1;if(g_pr)i_pr<=1;if(g_mg)i_mg<=1;if(g_gm)i_gm<=1;
      if(g_perm)perm_cnt<=perm_cnt+1;
      if(g_mu)begin mu_pend[kmu]<=mu_pend[kmu]&~sel_mu;if(sel_mu!=mu_pend[kmu])begin mu_conflicts<=mu_conflicts+1;retry_subsets<=retry_subsets+1;end end
      if(g_mw)mw_i<=1;if(g_dw)dw_i<=1;
      if(g_nu)begin nu_pend[knu]<=nu_pend[knu]&~sel_nu;if(sel_nu!=nu_pend[knu])begin nu_conflicts<=nu_conflicts+1;retry_subsets<=retry_subsets+1;end
       if(last_nu)begin variable_done<=1;row_start<=row_end;new_variable();
        if(variable_index==VARIABLES-1)state<=DONE_S;else variable_index<=variable_index+1;end end
     end
     if(do_compute)begin
      wide=$signed(bias_value)+$signed(sum_mu);marginal_value<=sat18(wide);decision_value<=sat18(wide)<=0;
      trace_variable<=variable_index;trace_bias<=bias_value;trace_sum<=sum_mu;trace_marginal<=sat18(wide);trace_decision<=sat18(wide)<=0;
      trace_weight_contribution<=(sat18(wide)<=0)?prior_cache:0;if(sat18(wide)<=0)candidate_weight<=candidate_weight+$signed(prior_cache);
      for(kf=0;kf<CACHE;kf=kf+1)if(kf<degree)begin nu_wide=$signed(sat18(wide))-$signed(mu_cache[kf]);nu_cache[kf]<=sat18(nu_wide);end
      for(kf=0;kf<NCH;kf=kf+1)nu_pend[kf]<=(degree>=(kf+1)*P)?{P{1'b1}}:(degree>kf*P?((1<<(degree-kf*P))-1):0);
      computed<=1;
     end
    end
    DONE_S:begin busy<=0;done<=1;state<=IDLE;end
    default:state<=IDLE;
   endcase
  end
 end
endmodule
`undef RELAY_BP_ASSERT_FAIL
