function [ids,raw,g]=taxi_spectral(folder)
% Rebuild the shared starting labels from training-day edges.
if nargin<1, folder='city'; end
E=taxi_data(folder,'edges.csv',4);E=E(E(:,1)<=21,:);
ids=unique([E(:,2);E(:,3)]);n=numel(ids);
[~,a]=ismember(E(:,2),ids);[~,b]=ismember(E(:,3),ids);
W=zeros(n);mass=zeros(n,1);
for d=1:21
    k=E(:,1)==d;A=full(sparse(a(k),b(k),E(k,4),n,n));A=A+A';
    W=W+A/(sum(A(:))/2)/21;mass=mass+sum(A,2);
end
mass=mass/sum(mass);parts={(1:n)'};
for level=1:2
    halves={};
    for k=1:numel(parts)
        p=parts{k};A=W(p,p);d=sum(A,2);s=zeros(size(d));s(d>0)=1./sqrt(d(d>0));
        L=diag(double(d>0))-(s*s').*A;[V,D]=eig((L+L')/2);[~,ord]=sort(diag(D));
        f=V(:,ord(2)).*s;[~,pivot]=max(abs(f));if f(pivot)<0, f=-f; end
        [~,ord]=sort(f);p=p(ord);h=floor(numel(p)/2);
        halves{end+1}=p(1:h);halves{end+1}=p(h+1:end);
    end
    parts=halves;
end
raw=zeros(n,1);for k=1:4,raw(parts{k})=k;end
g=raw; violation=@(v) max(.15-v,0)+max(v-.35,0);
while true
    vol=[sum(mass(g==1));sum(mass(g==2));sum(mass(g==3));sum(mass(g==4))];if sum(violation(vol))<1e-12, break; end
    best=inf;
    for a=1:n-1
        for b=a+1:n
            i=g(a);j=g(b);if i==j,continue;end
            d=mass(b)-mass(a);
            v=violation(vol(i)+d)+violation(vol(j)-d)-violation(vol(i))-violation(vol(j));
            if v<best,best=v;aa=a;bb=b;end
        end
    end
    assert(best < -1e-12);g([aa bb])=g([bb aa]);
end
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
