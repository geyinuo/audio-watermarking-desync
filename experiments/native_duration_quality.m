function native_duration_quality(manifest_path)
% PEAQ (McGill PQevalAudio) ODG for the duration batch. Reads a quality
% manifest (48 embedding jobs: source, reference_wav, marked_wav) and writes
% quality.json. Mirrors native_reproduction.m score_pair, decoupled from attacks.
spec = jsondecode(fileread(manifest_path));
root = fileparts(manifest_path);
self_scores = containers.Map('KeyType','char','ValueType','double');
template = struct('source','','index',0,'error','','odg',NaN,'self_odg',NaN);
quality = repmat(template,1,numel(spec.jobs));
addpath(spec.compat_dir);
for i = 1:numel(spec.jobs)
    job = spec.jobs(i);
    entry = template;
    entry.source = job.source;
    entry.index = i;
    entry.error = '';
    try
        old = pwd;
        cleanup = onCleanup(@() cd(old));
        cd(spec.peaq_dir);
        if ~isKey(self_scores, job.source)
            self_scores(job.source) = score_pair(job.reference_wav, job.reference_wav, ...
                fullfile(root, sprintf('self_%02d.log', i)));
        end
        entry.self_odg = self_scores(job.source);
        entry.odg = score_pair(job.reference_wav, job.marked_wav, ...
            fullfile(root, sprintf('quality_%02d.log', i)));
        clear cleanup
    catch err
        entry.error = getReport(err,'basic','hyperlinks','off');
        fprintf('QUALITY_ERROR %d: %s\n', i, entry.error);
    end
    quality(i) = entry;
    fid = fopen(fullfile(root,'quality.json'),'w');
    fwrite(fid,jsonencode(quality),'char'); fclose(fid);
    fprintf('QUALITY %d/%d ODG=%g\n', i, numel(spec.jobs), entry.odg);
end
fid = fopen(fullfile(root,'quality_complete.json'),'w');
fwrite(fid,'{"complete":true}','char'); fclose(fid);
end

function value = score_pair(reference, test, log_path)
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
