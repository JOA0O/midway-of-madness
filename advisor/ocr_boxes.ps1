param(
    [Parameter(Mandatory = $true)][string]$ImagePath,
    [Parameter(Mandatory = $true)][string]$OutPath
)

$ErrorActionPreference = 'Stop'

Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]

Function Await($WinRtTask, $ResultType) {
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}

[Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime] | Out-Null
[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics.Imaging, ContentType = WindowsRuntime] | Out-Null
[Windows.Globalization.Language, Windows.Foundation, ContentType = WindowsRuntime] | Out-Null
[Windows.Storage.Streams.InMemoryRandomAccessStream, Windows.Storage.Streams, ContentType = WindowsRuntime] | Out-Null
[Windows.Storage.Streams.DataWriter, Windows.Storage.Streams, ContentType = WindowsRuntime] | Out-Null

# WinRT 的 StorageFile.GetFileFromPathAsync 只允许访问「应用可访问」的目录：
# 当 TEMP 被重定向到非系统盘、或图片位于受保护/非代理盘符时，它会抛
# 0x80131500（One or more errors occurred），OCR 整条链路静默返回空结果。
# 兜底：用 System.IO 读字节，再灌进内存流解码，绕开 StorageFile 的路径校验。
$stream = $null
try {
    $file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync($ImagePath)) ([Windows.Storage.StorageFile])
    $stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
} catch {
    try {
        $bytes = [System.IO.File]::ReadAllBytes($ImagePath)
    } catch {
        throw "无法读取图片: $ImagePath ($($_.Exception.Message))"
    }
    $mem = New-Object Windows.Storage.Streams.InMemoryRandomAccessStream
    $writer = New-Object Windows.Storage.Streams.DataWriter($mem)
    $writer.WriteBytes([byte[]]$bytes)
    Await ($writer.StoreAsync()) ([UInt32]) | Out-Null
    $writer.DetachStream() | Out-Null
    $writer.Dispose()
    $mem.Seek(0) | Out-Null
    $stream = $mem
}

$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])

# 尝试依次使用中文与英文引擎，兼容 Dota 2 简中与英文界面
$engines = @()
foreach ($tag in @('zh-Hans-CN', 'en-US')) {
    try {
        $language = New-Object Windows.Globalization.Language $tag
        $e = [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($language)
        if ($e -ne $null) {
            $engines += @{ lang = $tag; engine = $e }
        }
    } catch {}
}
if ($engines.Count -eq 0) {
    $e = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
    if ($e -ne $null) {
        $engines += @{ lang = 'user-profile'; engine = $e }
    }
}

$records = New-Object System.Collections.ArrayList

foreach ($entry in $engines) {
    $res = Await ($entry.engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
    foreach ($line in $res.Lines) {
        $words = $line.Words
        if ($words.Count -eq 0) { continue }
        $minX = 1e9; $minY = 1e9; $maxX = -1e9; $maxY = -1e9
        $wordList = New-Object System.Collections.ArrayList
        foreach ($w in $words) {
            $r = $w.BoundingRect
            if ($r.X -lt $minX) { $minX = $r.X }
            if ($r.Y -lt $minY) { $minY = $r.Y }
            if (($r.X + $r.Width) -gt $maxX) { $maxX = $r.X + $r.Width }
            if (($r.Y + $r.Height) -gt $maxY) { $maxY = $r.Y + $r.Height }
            [void]$wordList.Add(@{
                text = $w.Text
                x = [Math]::Round($r.X, 1)
                y = [Math]::Round($r.Y, 1)
                w = [Math]::Round($r.Width, 1)
                h = [Math]::Round($r.Height, 1)
            })
        }
        [void]$records.Add(@{
            lang = $entry.lang
            text = $line.Text
            x = [Math]::Round($minX, 1)
            y = [Math]::Round($minY, 1)
            w = [Math]::Round($maxX - $minX, 1)
            h = [Math]::Round($maxY - $minY, 1)
            words = $wordList
        })
    }
}

$json = ConvertTo-Json -InputObject @($records) -Depth 5 -Compress
[System.IO.File]::WriteAllText($OutPath, $json, (New-Object System.Text.UTF8Encoding $false))
