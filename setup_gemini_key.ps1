$ErrorActionPreference = "Stop"
$envPath = Join-Path $PSScriptRoot ".env"
if (-not (Test-Path -LiteralPath $envPath)) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot ".env.example") -Destination $envPath
}

$key = Read-Host "Paste Gemini API key"
$lines = Get-Content -LiteralPath $envPath -Encoding UTF8

function Set-EnvLine {
    param(
        [string[]] $Lines,
        [string] $Name,
        [string] $Value
    )
    $prefix = "$Name="
    $updated = $false
    $result = foreach ($line in $Lines) {
        if ($line.StartsWith($prefix)) {
            $updated = $true
            "$prefix$Value"
        } else {
            $line
        }
    }
    if (-not $updated) {
        $result += "$prefix$Value"
    }
    return $result
}

$lines = Set-EnvLine -Lines $lines -Name "AI_PROVIDER" -Value "gemini"
$lines = Set-EnvLine -Lines $lines -Name "GEMINI_API_KEY" -Value $key
$lines = Set-EnvLine -Lines $lines -Name "GEMINI_MODEL" -Value "gemini-2.5-flash-lite"
$lines = Set-EnvLine -Lines $lines -Name "USE_OPENAI" -Value "true"
Set-Content -LiteralPath $envPath -Encoding UTF8 -Value $lines
Write-Host "Gemini API key saved to .env."
