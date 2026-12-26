function map=metisdice(A,k)
% Non-plotting metisdice(A,k) subset. Output is a ZERO-based row of labels.
% This deliberately ignores edge weights. Use flowcut_metis for weighted cuts.
map=flowcut_mex('PartGraphKway',A,k);
end
