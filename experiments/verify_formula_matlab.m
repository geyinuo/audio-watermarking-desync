function verify_formula_matlab(input_path,output_path)
% Independent MATLAB implementation of the explicitly selected interpretation.
data=load(input_path); jobs=data.jobs;
errors=zeros(numel(jobs),3);
for t=1:numel(jobs)
    job=jobs(t); x=double(job.host(:)); bits=double(job.bits(:)); L=numel(bits); N=floor(numel(x)/L);
    D=dct(reshape(x(1:N*L),N,L));
    lo=floor(double(job.multiplier)*N*[500 2500]/44100);
    mid=floor(double(job.multiplier)*N*[3000 6000]/44100);
    if ~job.matlab_endpoints, lo(1)=lo(1)+1;mid(1)=mid(1)+1;end
    lowvalues=zeros(L,1); values=zeros(L,1);
    for i=1:L
        lowvalues(i)=svd(D(lo(1):lo(2),i));
        values(i)=svd(D(mid(1):mid(2),i));
    end
    if job.use_sum, gamma=.23*sum(lowvalues);else,gamma=.23*mean(lowvalues);end
    targets=Q(values,bits,gamma,job.quantizer);
    for i=1:L
        [U,S,V]=svd(D(mid(1):mid(2),i),'econ');
        S(1,1)=targets(i);D(mid(1):mid(2),i)=U*S*V';
    end
    marked=x; marked(1:N*L)=reshape(idct(D),[],1);
    R=dct(reshape(marked(1:N*L),N,L));
    lowvalues=sqrt(sum(R(lo(1):lo(2),:).^2,1))';
    if job.use_sum, recovered_gamma=.23*sum(lowvalues);else,recovered_gamma=.23*mean(lowvalues);end
    received=sqrt(sum(R(mid(1):mid(2),:).^2,1))';
    decoded=abs(received-Q(received,ones(L,1),recovered_gamma,job.quantizer))<=...
            abs(received-Q(received,zeros(L,1),recovered_gamma,job.quantizer));
    errors(t,:)=[max(abs(marked-job.expected(:))),abs(gamma-job.gamma),mean(decoded~=bits)];
end
save(output_path,'errors','-v7');disp(errors);
end

function marks=Q(values,bits,gamma,mode)
cells=round(values/gamma);
if strcmp(mode,'nearest')
    offsets=.75-.5*bits;
    marks=(max(0,round(values/gamma-offsets))+offsets)*gamma;
else
    offsets=(2*bits-1)/4;
    if strcmp(mode,'literal'),offsets=offsets+((cells==0)&(bits==1));
    elseif strcmp(mode,'zero_bit0'),offsets=offsets+((cells==0)&(bits==0));
    else,error('Unknown quantizer');end
    marks=(cells+offsets)*gamma;
end
end
