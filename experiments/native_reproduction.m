function native_reproduction(manifest_path)
% Native MATLAB attacks plus the paper-cited McGill PEAQ implementation.
spec = jsondecode(fileread(manifest_path));
root = fileparts(manifest_path);
backend.matlab = version;
backend.audio = ver('audio');
fid = fopen(fullfile(root,'backend.json'),'w');
fwrite(fid,jsonencode(backend),'char'); fclose(fid);
factors = [0.8 0.9 1.1 1.2];
self_scores = containers.Map('KeyType','char','ValueType','double');
template = struct('source','','index',0,'error','','odg',NaN,'self_odg',NaN);
quality = repmat(template,1,numel(spec.jobs));
for i = 1:numel(spec.jobs)
    job = spec.jobs(i);
    data = load(job.input_mat);
    kinds = 1:2;
    if isfield(spec,'quality_only') && spec.quality_only, kinds = []; end
    for kind = kinds
        for f = 1:numel(factors)
            factor = factors(f);
            if kind == 1, attack = 'TSM'; else, attack = 'PSM'; end
            output = fullfile(root,sprintf('job_%02d_%s_%d.mat',i,attack,f));
            if ~isfile(output)
                if kind == 1
                    received = stretchAudio(data.marked,factor);
                else
                    received = shiftPitch(data.marked,12*log2(factor));
                end
                save(output,'received','-v7');
            end
        end
    end
    entry = template;
    entry.source = job.source;
    entry.index = i;
    entry.error = '';
    entry.odg = NaN;
    entry.self_odg = NaN;
    try
        addpath(spec.compat_dir);
        old = pwd;
        cleanup = onCleanup(@() cd(old));
        cd(spec.peaq_dir);
        if ~isKey(self_scores,job.source)
            self_scores(job.source) = score_pair(job.reference_wav,job.reference_wav,...
                fullfile(root,sprintf('self_%02d.log',i)));
        end
        entry.self_odg = self_scores(job.source);
        entry.odg = score_pair(job.reference_wav,job.marked_wav,...
            fullfile(root,sprintf('quality_%02d.log',i)));
        if i == 1
            control = score_pair(job.reference_wav,spec.control_wav,fullfile(root,'noise_control.log'));
            fid = fopen(fullfile(root,'control.json'),'w');
            fwrite(fid,jsonencode(struct('awgn_0db_odg',control)),'char'); fclose(fid);
        end
        clear cleanup
    catch error_info
        entry.error = getReport(error_info,'basic','hyperlinks','off');
        fprintf('QUALITY_ERROR %d: %s\n',i,entry.error);
    end
    quality(i) = entry;
    fid = fopen(fullfile(root,'quality.json'),'w');
    fwrite(fid,jsonencode(quality),'char'); fclose(fid);
    fprintf('NATIVE_JOB %d/%d ODG=%g\n',i,numel(spec.jobs),entry.odg);
end
fid = fopen(fullfile(root,'native_complete.json'),'w');
fwrite(fid,jsonencode(struct('complete',true,'jobs',numel(spec.jobs))),'char'); fclose(fid);
end

function value = score_pair(reference,test,log_path)
if isfile(log_path)
    log_text = fileread(log_path);
else
    log_text = evalc('PQevalAudio(reference,test);');
    fid = fopen(log_path,'w'); fwrite(fid,log_text,'char'); fclose(fid);
end
tokens = regexp(log_text,'Objective Difference Grade:\s*([-+0-9.eE]+)','tokens');
if numel(tokens) ~= 1
    error('Expected exactly one ODG value');
end
value = str2double(tokens{1}{1});
if ~isfinite(value), error('Nonfinite ODG'); end
end
