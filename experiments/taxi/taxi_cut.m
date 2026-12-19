function [labels, metrics] = taxi_cut(folder,seed,budget,lambda)
% From package root: [labels,metrics] = taxi_cut('city',0,1600,0.5);
% Rows of metrics: spectral, greedy, best5, kick, annealing, sampled KL, beam.
% Columns: evaluations, training J, held-out mean, held-out worst, held-out J.
if nargin<1, folder='city'; end
if nargin<2, seed=0; end
if nargin<3, budget=taxi_data(folder,'selected_budget.txt',1); end
if nargin<4, lambda=.5; end
assert(budget>=24 && budget==floor(budget) && lambda>=0 && lambda<=1);
I=taxi_data(folder,'initial.csv',3);
E=taxi_data(folder,'edges.csv',4);
ids=I(:,1); g0=I(:,3); n=numel(ids);
[~,u]=ismember(E(:,2),ids); [~,v]=ismember(E(:,3),ids);
M=zeros(n,n,31); mass=zeros(n,1);
for day=1:31
    k=E(:,1)==day; A=full(sparse(u(k),v(k),E(k,4),n,n)); A=A+A';
    if day<=21, mass=mass+sum(A,2); end
    M(:,:,day)=A/(sum(A(:))/2);
end
mass=mass/sum(mass); train=M(:,:,1:21);
start=struct('g',g0,'r',rates(g0,train),'vol',[sum(mass(g0==1));sum(mass(g0==2));sum(mass(g0==3));sum(mass(g0==4))],'last',[0 0]);
labels=zeros(n,7);metrics=zeros(7,5);
for m=1:7
    rng(seed); s=start; best=start; bestJ=cost(best.r,lambda);
    used=0; stale=0; kicks=0; deadline=inf; front={s};
    if m==5
        opts=sample(s,24,false(n,1),train,mass,lambda); used=24;
        increment=[opts.val]-bestJ; higher=increment(increment>1e-12);
        if isempty(higher), T0=.0001/(-log(.25)); else, T0=median(higher)/(-log(.25)); end
        [~,k]=min([opts.val]); p=opts(k);
        if p.val<bestJ-1e-12, s=child(s,p,mass); best=s; bestJ=p.val; end
    end
    while m>1 && used<budget
        if m==6
            s=best; locked=false(n,1);
            for j=1:4
                k=min(5,budget-used); opts=sample(s,k,locked,train,mass,lambda); used=used+k;
                [~,i]=min([opts.val]); p=opts(i); s=child(s,p,mass);
                locked([p.a p.b])=true;
                if p.val<bestJ-1e-12, best=s; bestJ=p.val; end
                if used==budget, break; end
            end
        elseif m==7
            parents=[]; vals=[]; choices={};
            for h=1:numel(front)
                k=min(5,budget-used);
                opts=sample(front{h},k,false(n,1),train,mass,lambda); used=used+k;
                for j=1:k
                    p=opts(j);
                    if isequal(front{h}.last,sort([p.a p.b])), continue; end
                    choices{end+1}=p; parents(end+1)=h; vals(end+1)=p.val;
                end
                if used==budget, break; end
            end
            [~,ord]=sort(vals); next={}; seen=zeros(n,0);
            for j=reshape(ord,1,[])
                p=choices{j}; c=child(front{parents(j)},p,mass);
                if ~isempty(seen) && any(all(bsxfun(@eq,seen,c.g),1)), continue; end
                next{end+1}=c; seen(:,end+1)=c.g;
                if p.val<bestJ-1e-12, best=c; bestJ=p.val; end
                if numel(next)==3, break; end
            end
            if isempty(next), front={best}; else, front=next; end
        else
            if m==4 && used>=deadline, s=best; deadline=inf; stale=0; end
            k=1; if m==3, k=min(5,budget-used); end
            opts=sample(s,k,false(n,1),train,mass,lambda); used=used+k;
            [~,i]=min([opts.val]); p=opts(i); dv=p.val-cost(s.r,lambda);
            take=dv < -1e-12;
            if m==5, T=T0*.01^(used/budget); take=take || rand()<exp(-max(0,dv)/T); end
            if m==4
                if kicks==0 && stale>=30 && isinf(deadline), kicks=2; deadline=used+32; end
                if kicks>0, take=true; kicks=kicks-1; end
            end
            if take
                s=child(s,p,mass); stale=0;
                if p.val<bestJ-1e-12, best=s; bestJ=p.val; end
            else
                stale=stale+1;
            end
        end
    end
    r=rates(best.g,M); labels(:,m)=best.g;
    assert(max(abs(r(1:21)-best.r))<1e-9 && isequal(sort(best.g),sort(g0)));
    assert(all(best.vol>=.15-1e-12) && all(best.vol<=.35+1e-12));
    metrics(m,:)=[used,cost(r(1:21),lambda),mean(r(22:31)),max(r(22:31)),cost(r(22:31),lambda)];
end
disp(metrics);
end

function f=cost(r,l)
f=(1-l)*mean(r)+l*max(r);
end
function r=rates(g,M)
mask=double(bsxfun(@ne,g,g'));r=zeros(1,size(M,3));
for d=1:numel(r), A=M(:,:,d); r(d)=sum(sum(A.*mask))/2; end
end
function opts=sample(s,k,locked,M,mass,l)
g=s.g;n=numel(g);
opts=struct('a',{},'b',{},'r',{},'val',{});
for t=1:k
    while true
        a=randi(n);b=randi(n);i=g(a);j=g(b);
        if i==j || locked(a) || locked(b), continue; end
        d=mass(b)-mass(a); v=[s.vol(i)+d,s.vol(j)-d];
        if min(v)>=.15-1e-12 && max(v)<=.35+1e-12, break; end
    end
    sig=double(g==i)-double(g==j);
    D=reshape(M(a,:,:)-M(b,:,:),n,[]);
    r=s.r+sig'*D+2*reshape(M(a,b,:),1,[]);
    opts(t)=struct('a',a,'b',b,'r',r,'val',cost(r,l));
end
end
function c=child(s,p,mass)
c=s; a=p.a; b=p.b; i=s.g(a); j=s.g(b); d=mass(b)-mass(a);
c.g([a b])=s.g([b a]);c.r=p.r;c.vol(i)=c.vol(i)+d;c.vol(j)=c.vol(j)-d;
c.last=sort([a b]);
end



function x=taxi_data(folder,name,n)
path=fullfile(folder,name);
fid=fopen(path,'r');
if fid<0, error(['Cannot open ' path]); end
if n==1
    x=fscanf(fid,'%f');
else
    header=fgetl(fid);
    fmt=[repmat('%f,',1,n-1) '%f'];
    x=fscanf(fid,fmt,[n,Inf])';
end
fclose(fid);
end
