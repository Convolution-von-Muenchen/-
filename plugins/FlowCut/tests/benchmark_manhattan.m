function times=benchmark_manhattan()
% Both solvers write tmp/ files, including the baseline's bt_*.txt.
% Exclude startup, seed export, warmup, and validation from the timings.
addpath('extensions');
times=zeros(4,2);
for trial=0:4
    for side=mod([0 1]+trial,2)
        if side==0
            tic; refine(); original=toc;
        else
            tic; refine_flowcut(); plugin=toc;
        end
    end
    check_file('trace');
    check_file('neighborhood');
    if trial>0
        times(trial,:)=[original plugin];
        fprintf('Pair %d: %.6f s / %.6f s\n',trial,original,plugin);
    end
end
fid=fopen('tmp/flowcut_timing.csv','w'); assert(fid>=0);
fprintf(fid,'original_s,flowcut_s\n');
fprintf(fid,'%.12g,%.12g\n',times'); fclose(fid);
fprintf('Median speedup: %.2fx\n',median(times(:,1))/median(times(:,2)));
end

function check_file(name)
a=read_values(['tmp/bt_' name '.txt']);
b=read_values(['tmp/flowcut_' name '.txt']);
assert(isequal(size(a),size(b)) && ~isempty(a) && max(abs(a-b))<1e-11);
end

function values=read_values(file)
fid=fopen(file,'r'); assert(fid>=0);
values=fscanf(fid,'%f'); fclose(fid);
end
