function [y, fs, nbits] = wavread(filename, selection)
% Compatibility for the two legacy calls used by McGill PQevalAudio v1r0.
info = audioinfo(filename);
fs = info.SampleRate;
nbits = info.BitsPerSample;
if nargin == 2 && (ischar(selection) || isstring(selection)) && strcmp(selection, 'size')
    y = [info.TotalSamples, info.NumChannels];
elseif nargin == 2 && isnumeric(selection) && numel(selection) == 2
    y = audioread(filename, selection);
elseif nargin == 1
    y = audioread(filename);
else
    error('Unsupported legacy wavread call');
end
end
