# Runner used (resumable): RBP_ROOT=<repo copy> ALPHA=28 python run_p_sweep.py P NSHOTS SAMPLE_SEED OUT.csv 2
# Depends on results/layered-relay-bp-heldout-check/layered_core.py. Per shot: stim-sample the frozen circuit of p, decode engines 0,1
# with decode_layered and decode_flood (same legs/gamma seeds), score with logical-action match and syndrome convergence.
# (Full source was run in the cloud workspace; this header documents it. See layered_core.py for decoders.)
