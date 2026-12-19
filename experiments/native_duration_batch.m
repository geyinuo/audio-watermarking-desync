function native_duration_batch(manifest_path)
% Native TSM/PSM attacks for the duration-generalization batch (experiment A).
% Each job carries a condition: 'default' (stretchAudio/shiftPitch defaults) or
% a windowed/phase-locked setting (sqrt-Hann + LockPhase). Writes case_%03d.mat.
spec = jsondecode(fileread(manifest_path));
root = fileparts(manifest_path);
metadata = struct('matlab',version,'audio',ver('audio'));
fid = fopen(fullfile(root,'backend.json'),'w');
fwrite(fid,jsonencode(metadata),'char'); fclose(fid);
for i = 1:numel(spec.jobs)
    job = spec.jobs(i);
    data = load(job.input_mat);
    output = fullfile(root, sprintf('case_%03d.mat', i));
    if ~isfile(output)
        received = apply_cond(data.marked, job.attack, job.factor, job.condition);
        save(output, 'received', '-v7');
    end
    if mod(i, 32) == 0, fprintf('ATTACK_CASE %d/%d\n', i, numel(spec.jobs)); end
end
fid = fopen(fullfile(root,'complete.json'),'w');
fwrite(fid,'{"complete":true}','char'); fclose(fid);
end

function y = apply_cond(x, attack, factor, condition)
if isfield(condition,'is_default') && condition.is_default
    if strcmp(attack,'TSM')
        y = stretchAudio(x, factor);
    else
        y = shiftPitch(x, 12*log2(factor));
    end
else
    window = sqrt(hann(double(condition.n_fft),'periodic'));
    if strcmp(attack,'TSM')
        y = stretchAudio(x, factor, Window=window, LockPhase=logical(condition.lock_phase));
    else
        y = shiftPitch(x, 12*log2(factor), Window=window, LockPhase=logical(condition.lock_phase));
    end
end
end
