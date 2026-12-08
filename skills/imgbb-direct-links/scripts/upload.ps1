#requires -Version 7.0
[CmdletBinding(DefaultParameterSetName='Upload')]
param(
    [Parameter(Mandatory, Position=0)][string[]]$Path,
    [Parameter(ParameterSetName='Upload')][switch]$PromptForKey,
    [Parameter(Mandatory, ParameterSetName='Verify')][uri]$VerifyUrl
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

function Assert-DirectLink([uri]$Url) {
    if (!$Url -or !$Url.IsAbsoluteUri -or $Url.Scheme -ne 'https' -or
        $Url.Host -ne 'i.ibb.co' -or $Url.UserInfo -or !$Url.IsDefaultPort) {
        throw 'Unexpected ImgBB direct URL. Inspect the upload result before proceeding.'
    }
}

function Test-DirectImage([IO.FileInfo]$File, [uri]$Url) {
    Assert-DirectLink $Url
    try {
        $response = Invoke-WebRequest -Uri $Url -TimeoutSec 30 -SkipHttpErrorCheck
    } catch { throw "GET failed for $($File.Name). Retry verification with -VerifyUrl." }
    $mime = $response.Headers['Content-Type'] -join ','
    if ($response.StatusCode -ne 200 -or $mime -notlike 'image/*' -or
        $response.Content -isnot [byte[]] -or $response.Content.Length -eq 0) {
        throw "Image verification failed for $($File.Name). HTTP $($response.StatusCode), MIME $mime."
    }
    $sha = [Security.Cryptography.SHA256]::Create()
    try { $hash = [BitConverter]::ToString($sha.ComputeHash($response.Content)).Replace('-', '') }
    finally { $sha.Dispose() }
    $identical = $hash -eq (Get-FileHash -LiteralPath $File.FullName -Algorithm SHA256).Hash
    $status = if ($identical) { 'verified' } else { 'image_changed' }
    [pscustomobject]@{status=$status; file=$File.Name; url=$Url.AbsoluteUri; mime=$mime; bytes=$response.Content.Length} | ConvertTo-Json -Compress
}

if ($VerifyUrl -and $Path.Count -ne 1) { throw 'Verification takes one file and its direct URL.' }
$files = @(foreach ($p in $Path) {
    $item = Get-Item -LiteralPath $p
    if ($item -isnot [IO.FileInfo] -or $item.Length -eq 0 -or $item.Length -gt 32MB) {
        throw "Expected a non-empty image file up to 32 MB: $p"
    }
    $item
})
if (($files.FullName | Sort-Object -Unique).Count -ne $files.Count) { throw 'Duplicate input path.' }
if ($VerifyUrl) { Test-DirectImage $files[0] $VerifyUrl; return }

$secret = $null
try {
    if ($PromptForKey) {
        $secret = Read-Host 'ImgBB API key' -AsSecureString
        $keyValue = [Net.NetworkCredential]::new('', $secret).Password
    } else {
        $keyValue = $env:IMGBB_API_KEY
        if ([string]::IsNullOrWhiteSpace($keyValue) -and $IsWindows) {
            $keyValue = [Environment]::GetEnvironmentVariable('IMGBB_API_KEY', 'User')
        }
    }
    if ([string]::IsNullOrWhiteSpace($keyValue)) { throw 'Set IMGBB_API_KEY or use -PromptForKey.' }
    foreach ($file in $files) {
        $form = @{key=$keyValue; image=$file; name=$file.BaseName}
        try {
            $result = Invoke-RestMethod -Method Post -Uri 'https://api.imgbb.com/1/upload' -Form $form -MaximumRedirection 0 -TimeoutSec 60 -SkipHttpErrorCheck -StatusCodeVariable http
        } catch { throw "Upload outcome unknown for $($file.Name). Check existing uploads before retrying." }
        finally { $form.Clear() }
        if ($http -ne 200 -or $result.success -ne $true -or !$result.data.url) {
            throw "Upload not confirmed for $($file.Name). HTTP $http, ImgBB error $($result.error.code)."
        }
        $url = [uri]$result.data.url
        Assert-DirectLink $url
        [pscustomobject]@{status='uploaded'; file=$file.Name; url=$url.AbsoluteUri} | ConvertTo-Json -Compress
        Test-DirectImage $file $url
    }
} finally {
    $keyValue = $null
    if ($null -ne $secret) { $secret.Dispose() }
}
