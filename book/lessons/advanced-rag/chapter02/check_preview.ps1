param(
    [switch]$Local,
    [string]$Url
)
$ErrorActionPreference = 'Stop'
if ($Local -and $Url) { throw 'Use -Local or -Url, not both.' }
if ($Local) {
    $base = 'http://127.0.0.1:8000'
} else {
    if (-not $Url) { $Url = $env:RAG_PREVIEW_URL }
    if (-not $Url) {
        Write-Host 'Supply your approved Preview URL via -Url or RAG_PREVIEW_URL.'
        exit 2
    }
    $parsed = $null
    if (-not [Uri]::TryCreate($Url,[UriKind]::Absolute,[ref]$parsed) -or
        $parsed.Scheme -ne 'https' -or
        -not $parsed.Host.EndsWith('.vercel.app',[StringComparison]::OrdinalIgnoreCase) -or
        $parsed.UserInfo -or $parsed.Query -or $parsed.Fragment -or
        $parsed.AbsolutePath -ne '/' -or -not $parsed.IsDefaultPort) {
        throw 'Expected an approved HTTPS Vercel Preview origin.'
    }
    $base = $parsed.GetLeftPart([UriPartial]::Authority)
}
function Invoke-PreviewCheck {
    param([string]$Path,[string]$Method='Get',[string]$Body)
    try {
        $params = @{Uri=($base+$Path);Method=$Method;TimeoutSec=30;MaximumRedirection=0;ErrorAction='Stop'}
        if ($Method -eq 'Post') {
            $params.ContentType='application/json; charset=utf-8'
            $params.Body=[Text.Encoding]::UTF8.GetBytes($Body)
        }
        return Invoke-RestMethod @params
    } catch {
        $code = $null
        if ($_.Exception.Response) { $code = [int]$_.Exception.Response.StatusCode }
        if ($code -in 401,403) {
            Write-Host "AUTH_REQUIRED ($code): verify in your authenticated browser. Deployment protection was not changed."
        } elseif ($code) {
            Write-Host "HTTP_ERROR ($code): $Path"
        } else {
            Write-Host "NETWORK_OR_REDIRECT_ERROR: $Path"
        }
        exit 1
    }
}
$health = Invoke-PreviewCheck -Path '/api/health'
if ($health.status -ne 'ok' -or $health.mode -ne 'instructor-poc') { throw 'Unexpected health contract.' }
Write-Host 'HEALTH: PASS'
foreach ($q in @('법령','예방')) {
    $body = @{question=$q;live=$false} | ConvertTo-Json -Compress
    $result = Invoke-PreviewCheck -Path '/api/query' -Method Post -Body $body
    if ($result.mode -ne 'MOCK' -or $result.usage.embedding_calls -ne 0 -or $result.usage.llm_calls -ne 0) {
        throw 'Unexpected MOCK contract.'
    }
    Write-Host "MOCK: PASS ($q)"
}
