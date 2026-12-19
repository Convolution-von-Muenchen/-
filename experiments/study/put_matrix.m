function put_matrix(name,values)
handle=fopen(['results/' name '.txt'],'w');
assert(handle>=0);
pattern=[repmat('%.13g ',1,size(values,2)-1) '%.13g\n'];
fprintf(handle,pattern,values');
fclose(handle);
end
