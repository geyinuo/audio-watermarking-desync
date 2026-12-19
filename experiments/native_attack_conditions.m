function native_attack_conditions(manifest_path)
spec=jsondecode(fileread(manifest_path));root=fileparts(manifest_path);
metadata=struct('matlab',version,'audio',ver('audio'));
fid=fopen(fullfile(root,'backend.json'),'w');fwrite(fid,jsonencode(metadata),'char');fclose(fid);
% Verify attack semantics independently of music and watermark performance.
tone=sin(2*pi*1000*(0:3*44100-1)'/44100);
checks=[];
for c=1:numel(spec.conditions)
    condition=spec.conditions(c);
    for kind=1:2
        for factor=[.8 .9 1.1 1.2]
            if kind==1,attack='TSM';else,attack='PSM';end
            received=apply(tone,attack,factor,condition);
            segment=received(2049:end-2048);
            power=abs(fft(segment.*hann(numel(segment),'periodic')));
            [~,bin]=max(power(1:floor(end/2)));
            hz=(bin-1)*44100/numel(segment);
            if kind==1
                expected_hz=1000;expected_samples=numel(tone)/factor;
            else
                expected_hz=1000*factor;expected_samples=numel(tone);
            end
            assert(abs(hz-expected_hz)<10,'Unexpected pitch');
            assert(abs(numel(received)/expected_samples-1)<.02,'Unexpected duration');
            entry=struct('condition',condition.name,'attack',attack,'factor',factor,...
                'measured_hz',hz,'samples',numel(received),'expected_samples',expected_samples);
            if isempty(checks),checks=entry;else,checks(end+1)=entry;end
        end
    end
end
fid=fopen(fullfile(root,'tone_checks.json'),'w');fwrite(fid,jsonencode(checks),'char');fclose(fid);
for i=1:numel(spec.jobs)
    job=spec.jobs(i);data=load(job.input_mat);
    output=fullfile(root,sprintf('case_%03d.mat',i));
    if ~isfile(output)
        received=apply(data.marked,job.attack,job.factor,job.condition);
        save(output,'received','-v7');
    end
    if mod(i,16)==0,fprintf('ATTACK_CASE %d/%d\n',i,numel(spec.jobs));end
end
fid=fopen(fullfile(root,'complete.json'),'w');fwrite(fid,'{"complete":true}','char');fclose(fid);
end

function y=apply(x,attack,factor,condition)
window=sqrt(hann(double(condition.n_fft),'periodic'));
if strcmp(attack,'TSM')
    y=stretchAudio(x,factor,Window=window,LockPhase=logical(condition.lock_phase));
else
    y=shiftPitch(x,12*log2(factor),Window=window,LockPhase=logical(condition.lock_phase));
end
end
