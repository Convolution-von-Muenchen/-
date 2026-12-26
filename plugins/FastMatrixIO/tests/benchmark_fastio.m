function benchmark_fastio()
% Independent working directory prepared by tests/prepare.py.
verify_input('data/adj.txt',64);
verify_input('tmp/mass.txt',64);
verify_input('tmp/duration.txt',64);
verify_input('tmp/flows.txt',2016);
verify_input('tmp/months.txt',1);
verify_input('tmp/seeds.txt',64);
disp('ALL_INPUTS_EQUAL');
reference=fetchrows('extensions/data/baltamatica_trace.txt',67);
counts=fetchrows('extensions/data/baltamatica_neighborhood.txt',5);
% One warm-up, then each of the six orders once.
orders=[1 2 3; 1 2 3; 2 3 1; 3 1 2; 3 2 1; 2 1 3; 1 3 2];
for trial=0:6
    stats=zeros(3,13);
    for pos=1:3
        side=orders(trial+1,pos);
        if side==1
            stats(side,:)=phase_original();
        elseif side==2
            stats(side,:)=phase_plugin();
        else
            stats(side,:)=phase_fast();
        end
    end
    a=fetchrows('tmp/bt_trace.txt',67);
    b=fetchrows('tmp/flowcut_trace.txt',67);
    c=fetchrows('tmp/fastio_trace.txt',67);
    x=fetchrows('tmp/bt_neighborhood.txt',5);
    y=fetchrows('tmp/flowcut_neighborhood.txt',5);
    z=fetchrows('tmp/fastio_neighborhood.txt',5);
    assert(isequal(b,c) && isequal(y,z));
    assert(isequal(a(:,[1 2 4:end]),b(:,[1 2 4:end])) && isequal(x(:,1:4),y(:,1:4)));
    assert(isequal(a(:,[1 2 4:end]),reference(:,[1 2 4:end])) && isequal(x(:,1:4),counts(:,1:4)));
    err=max(abs(a(:,3)-c(:,3)));
    auditerr=max(abs(x(:,5)-z(:,5)));
    assert(max(abs(a(:,3)-reference(:,3)))<1e-11 && max(abs(x(:,5)-counts(:,5)))<1e-11);
    assert(err<1e-11 && auditerr<1e-11);
    if trial==0
        fid=fopen('times.csv','w');
        fprintf(fid,'trial,position,method,read_s,prepare_s,select_s,search_s,output_s,core_s,total_s,adj_s,mass_s,duration_s,flows_s,months_s,seeds_s,max_J_diff,max_neighborhood_diff,final_J\n');
    else
        fid=fopen('times.csv','a');
    end
    finals=[a(end,3) b(end,3) c(end,3)];
    for pos=1:3
        side=orders(trial+1,pos);
        fprintf(fid,'%d,%d,%d,',trial,pos,side);
        fprintf(fid,'%.15g,',[stats(side,:) err auditerr]);
        fprintf(fid,'%.17g\n',finals(side));
    end
    fclose(fid);
    fprintf('VERIFIED TRIAL %d\n',trial);
end
disp('FASTIO_BENCHMARK_OK');
end

function verify_input(path,width)
ref=fetchrows(path,width);
a=fastreadmatrix(path,width);
b=fastreadmatrix(path,0,1);
assert(isequal(a,ref) && isequal(b,ref));
fprintf('Input %s exact match: %d x %d\n',path,size(a,1),size(a,2));
end

function m=fetchrows(file,n)
fid=fopen(file,'r'); assert(fid>=0);
m=fscanf(fid,'%f',[n,Inf])'; fclose(fid);
end
