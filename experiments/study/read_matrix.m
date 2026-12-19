function values=read_matrix(name,width)
handle=fopen(['data/' name '.txt'],'r');
assert(handle>=0);
values=fscanf(handle,'%f',[width,Inf])';
fclose(handle);
end
