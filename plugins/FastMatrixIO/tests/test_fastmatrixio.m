function test_fastmatrixio()
% Prepare the fixtures with fixtures.py before running this test.
a=fastreadmatrix('fixtures/numbers.csv');
assert(isequal(a,[1.5 2 -0.03;0.5 0 100]));
a=fastreadmatrix('fixtures/sample data.txt',3,1);
assert(isequal(a,[1 2 3;4 5 6]));
b=fastreadmatrix(fullfile(pwd,'fixtures','sample data.txt'));
assert(isequal(a,b));
a=fastreadmatrix("fixtures/numbers.csv",3);
assert(isequal(a,[1.5 2 -0.03;0.5 0 100]));
a=fastreadmatrix('fixtures/矩阵.txt',1);
assert(isequal(a,[12;-99]));
a=fastreadmatrix('fixtures/empty.txt');
assert(isempty(a));
a=fastreadmatrix('fixtures/wide.txt',3,4);
assert(isequal(a,[1234567890123456 12.5 1e-12]));
reject('missing.txt',0,1);
reject('sample data.txt',2,1);
reject('sample data.txt',0,0);
reject('sample data.txt',-1,1);
reject('sample data.txt',1.5,1);
reject('sample data.txt',0,17);
reject('ragged.txt',0,1);
reject('extra.txt',0,1);
reject('bad.csv',3,1);
reject('trail.csv',0,1);
reject('header.csv',0,1);
reject('nan.txt',0,1);
reject('overflow.txt',0,1);
reject('suffix.txt',0,1);
reject('nul.txt',0,1);
reject('parallel.txt',4,4);
a=fastreadmatrix('fixtures/sample data.txt');
assert(isequal(a,[1 2 3;4 5 6]));
disp('FASTIO_TESTS_OK');
end

function reject(name,width,workers)
failed=false;
try
    a=fastreadmatrix(['fixtures/' name],width,workers);
catch
    failed=true;
end
assert(failed);
end
