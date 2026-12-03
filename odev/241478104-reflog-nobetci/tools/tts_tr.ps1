# Windows yerleşik Türkçe sesiyle (OneCore, ör. "Tolga") metni WAV dosyasına çevirir.
# Kullanım: powershell -ExecutionPolicy Bypass -File tools/tts_tr.ps1 -Manifest tts.json
# tts.json: [{"text": "...", "out": "C:/.../RESET_HARD_01.wav"}, ...]
param([Parameter(Mandatory = $true)][string]$Manifest)

$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null = [Windows.Media.SpeechSynthesis.SpeechSynthesizer, Windows.Media.SpeechSynthesis, ContentType = WindowsRuntime]
$null = [Windows.Storage.Streams.DataReader, Windows.Storage.Streams, ContentType = WindowsRuntime]

$asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
} | Select-Object -First 1

function Wait-Op($op, [Type]$type) {
    $task = $asTask.MakeGenericMethod($type).Invoke($null, @($op))
    $null = $task.Wait(-1)
    return $task.Result
}

$synth = New-Object Windows.Media.SpeechSynthesis.SpeechSynthesizer
$voice = [Windows.Media.SpeechSynthesis.SpeechSynthesizer]::AllVoices |
    Where-Object { $_.Language -eq 'tr-TR' } | Select-Object -First 1
if (-not $voice) { throw 'Türkçe (tr-TR) ses bulunamadı. Ayarlar > Zaman ve dil > Konuşma bölümünden ekleyin.' }
$synth.Voice = $voice
$synth.Options.SpeakingRate = 1.05

$items = Get-Content -Raw -Encoding UTF8 $Manifest | ConvertFrom-Json
foreach ($item in $items) {
    $stream = Wait-Op ($synth.SynthesizeTextToStreamAsync($item.text)) ([Windows.Media.SpeechSynthesis.SpeechSynthesisStream])
    $reader = New-Object Windows.Storage.Streams.DataReader($stream.GetInputStreamAt(0))
    $size = [uint32]$stream.Size
    $null = Wait-Op ($reader.LoadAsync($size)) ([uint32])
    $bytes = New-Object byte[] $size
    $reader.ReadBytes($bytes)
    [IO.File]::WriteAllBytes($item.out, $bytes)
    Write-Output ("TTS: " + [IO.Path]::GetFileName($item.out) + " (" + $voice.DisplayName + ")")
}
