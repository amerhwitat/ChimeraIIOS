#requires -Version 5.1
<#
  Lightweight, reproducible APK build without Gradle/AGP.

  Why: this host has ~1.5 GB free RAM and WSL restarts under Gradle daemons. This script drives the
  Android SDK build-tools directly:
      kotlinc  -> classes
      aapt2    -> resources + manifest + assets
      d8       -> classes.dex
      zipalign -> alignment
      apksigner-> debug signature

  It also compiles and runs the JVM self-test for the pure-logic layer (no Android, no device).

  Usage:
      powershell -ExecutionPolicy Bypass -File build-apk.ps1
      powershell -ExecutionPolicy Bypass -File build-apk.ps1 -SkipTests
#>
[CmdletBinding()]
param(
    [switch]$SkipTests
)

$ErrorActionPreference = 'Continue'
Set-StrictMode -Version Latest

function Step($message) { Write-Host "`n== $message" -ForegroundColor Cyan }
function Info($message) { Write-Host "   $message" }
function Fail($message) { Write-Host "FAILED: $message" -ForegroundColor Red; exit 1 }

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$AppMain = Join-Path $Root 'app\src\main'
$AppTest = Join-Path $Root 'app\src\test\java'
$JavaSrc = Join-Path $AppMain 'java'
$ResDir = Join-Path $AppMain 'res'
$AssetsDir = Join-Path $AppMain 'assets'
$Manifest = Join-Path $AppMain 'AndroidManifest.xml'

$Build = Join-Path $Root 'build\manual'
$GenDir = Join-Path $Build 'gen'
$ResCompiled = Join-Path $Build 'res-compiled'
$ClassesDir = Join-Path $Build 'classes'
$DexDir = Join-Path $Build 'dex'
$BaseApk = Join-Path $Build 'base-unsigned.apk'
$WithDexApk = Join-Path $Build 'with-dex.apk'
$AlignedApk = Join-Path $Build 'aligned.apk'
$SignedApk = Join-Path $Build 'koronos-mobile-0.4.0-debug.apk'
$TestClasses = Join-Path $Build 'test-classes'
$CoreClasses = Join-Path $Build 'jvm-core-classes'
$ClassesJar = Join-Path $Build 'classes.jar'
$Keystore = Join-Path $env:USERPROFILE '.android\debug.keystore'
$Evidence = Join-Path $Build 'BUILD-EVIDENCE.txt'

# ---------------------------------------------------------------- tool discovery
$Sdk = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } elseif ($env:ANDROID_SDK_ROOT) { $env:ANDROID_SDK_ROOT } else { Join-Path $env:LOCALAPPDATA 'Android\Sdk' }
$BuildTools = Join-Path $Sdk 'build-tools\36.0.0'
$Aapt2 = Join-Path $BuildTools 'aapt2.exe'
$D8 = Join-Path $BuildTools 'd8.bat'
$ZipAlign = Join-Path $BuildTools 'zipalign.exe'
$ApkSigner = Join-Path $BuildTools 'apksigner.bat'
$DexDump = Join-Path $BuildTools 'dexdump.exe'
$AndroidJar = Join-Path $Sdk 'platforms\android-36\android.jar'
$javaVersionShort = (& cmd.exe /c 'java -version 2>&1' | Out-String).Trim()
$javaVersionShort = ($javaVersionShort -split "`r?`n" | Where-Object { $_ -match '\S' } | Select-Object -First 1)
if (-not $javaVersionShort) { $javaVersionShort = 'unknown' }

$KotlinHome = Join-Path $env:LOCALAPPDATA 'kotlin-compiler-2.4.21'
$Kotlinc = Join-Path $KotlinHome 'bin\kotlinc.bat'
$KotlinStdlib = Join-Path $KotlinHome 'lib\kotlin-stdlib.jar'

$JsonJar = Join-Path $env:LOCALAPPDATA 'Temp\opencode\jvm-libs\json.jar'

foreach ($tool in @($Aapt2, $D8, $ZipAlign, $ApkSigner, $AndroidJar, $Kotlinc, $KotlinStdlib, $JsonJar)) {
    if (-not (Test-Path $tool)) { Fail "missing tool: $tool" }
}

$Keytool = $null
$cmd = Get-Command keytool.exe -ErrorAction SilentlyContinue
if ($cmd) {
    $Keytool = $cmd.Source
} else {
    $propText = ''
    $previousPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $propText = (& java -XshowSettings:properties -version 2>&1) -join "`n"
    } catch {
        $propText = ''
    } finally {
        $ErrorActionPreference = $previousPreference
    }
    $javaHome = $null
    if ($propText -match 'java\.home = (.+)') { $javaHome = $Matches[1].Trim() }
    if ($javaHome -and (Test-Path (Join-Path $javaHome 'bin\keytool.exe'))) {
        $Keytool = Join-Path $javaHome 'bin\keytool.exe'
    }
}
if (-not $Keytool) { Fail 'keytool not found (needed to create the debug keystore)' }
$JdkBin = Split-Path -Parent $Keytool
$JarTool = Join-Path $JdkBin 'jar.exe'
if (-not (Test-Path $JarTool)) { Fail "jar.exe not found next to keytool: $JarTool" }

Info "root        : $Root"
Info "sdk         : $Sdk"
Info "build-tools : $BuildTools"
Info "kotlin      : $Kotlinc"

# ---------------------------------------------------------------- clean
Step 'Cleaning previous outputs'
foreach ($dir in @($GenDir, $ResCompiled, $ClassesDir, $DexDir, $TestClasses, $CoreClasses)) {
    if (Test-Path $dir) { Remove-Item $dir -Recurse -Force }
    New-Item -ItemType Directory -Force -Path $dir | Out-Null
}
foreach ($file in @($BaseApk, $WithDexApk, $AlignedApk, $SignedApk, $Evidence, $ClassesJar)) {
    if (Test-Path $file) { Remove-Item $file -Force }
}
$startedAt = Get-Date
$voiceJsStatus = 'SKIPPED (node not found)'

# ---------------------------------------------------------------- JVM self-test
if (-not $SkipTests) {
    Step 'Compiling pure-logic sources for the JVM'
    $coreSources = @(
        'CoreLogic.kt', 'HttpEngine.kt', 'PublicAddress.kt', 'Diagnostics.kt', 'SearchService.kt',
        'Discovery.kt', 'VoicePolicy.kt', 'LogBus.kt', 'SettingsSnapshot.kt'
    ) | ForEach-Object { Join-Path $JavaSrc "com\amerhwitat\chimera\mobile\$_" }
    foreach ($src in $coreSources) { if (-not (Test-Path $src)) { Fail "missing source $src" } }

    $env:JAVA_OPTS = '-Xmx1024m'
    & $Kotlinc -classpath $JsonJar -jvm-target 17 -nowarn -d $CoreClasses $coreSources 2>&1 | Out-String | Write-Host
    if ($LASTEXITCODE -ne 0) { Fail 'kotlinc failed for JVM core' }

    Step 'Compiling JVM self-test'
    $testSource = Join-Path $AppTest 'com\amerhwitat\chimera\mobile\CoreSelfTest.kt'
    & $Kotlinc -classpath "$CoreClasses;$JsonJar" -jvm-target 17 -nowarn -d $TestClasses $testSource 2>&1 | Out-String | Write-Host
    if ($LASTEXITCODE -ne 0) { Fail 'kotlinc failed for self-test' }

    Step 'Running JVM self-test'
    & java -cp "$TestClasses;$CoreClasses;$JsonJar;$KotlinStdlib" com.amerhwitat.chimera.mobile.CoreSelfTestKt
    if ($LASTEXITCODE -ne 0) { Fail 'JVM self-test reported failures' }
} else {
    Info 'JVM self-test skipped by request'
}

# ---------------------------------------------------------------- VoiceConnect page check
$node = Get-Command node.exe -ErrorAction SilentlyContinue
if ($node) {
    Step 'Checking VoiceConnect page wiring with node'
    & node (Join-Path $Root 'tools\check-voice-js.js') (Join-Path $AssetsDir 'voiceconnect.html')
    if ($LASTEXITCODE -ne 0) { Fail 'VoiceConnect page check failed' }
    $voiceJsStatus = 'PASS (policy + protocol wiring; real WebRTC not exercised)'
} else {
    Info 'node.exe not found; skipping VoiceConnect page check'
}

# ---------------------------------------------------------------- Kotlin -> classes
Step 'Compiling Android sources with kotlinc'
$mainSources = Get-ChildItem -Path $JavaSrc -Recurse -Filter *.kt | ForEach-Object { $_.FullName }
Info "sources: $($mainSources.Count)"
$env:JAVA_OPTS = '-Xmx1200m'
& $Kotlinc -classpath $AndroidJar -jvm-target 17 -d $ClassesDir $mainSources 2>&1 | Out-String | Write-Host
if ($LASTEXITCODE -ne 0) { Fail 'kotlinc failed for Android sources' }
$classCount = (Get-ChildItem -Path $ClassesDir -Recurse -Filter *.class | Measure-Object).Count
Info "class files: $classCount"
if ($classCount -lt 20) { Fail "suspiciously few class files ($classCount)" }

# ---------------------------------------------------------------- aapt2 resources + link
Step 'aapt2: compile resources'
$compiledArgs = @()
if (Test-Path $ResDir) {
    & $Aapt2 compile --dir $ResDir -o $ResCompiled 2>&1 | Out-String | Write-Host
    if ($LASTEXITCODE -ne 0) { Fail 'aapt2 compile failed' }
    $compiledArgs = Get-ChildItem -Path $ResCompiled -Filter *.flat | ForEach-Object { $_.FullName }
} else {
    Info 'no res/ directory; linking framework resources only'
}

Step 'aapt2: link manifest, assets, resources'
$aaptArgs = @(
    'link',
    '-o', $BaseApk,
    '--manifest', $Manifest,
    '-I', $AndroidJar,
    '-A', $AssetsDir,
    '--java', $GenDir,
    '--min-sdk-version', '26',
    '--target-sdk-version', '36',
    '--version-code', '4',
    '--version-name', '0.4.0',
    '--auto-add-overlay'
) + $compiledArgs
& $Aapt2 @aaptArgs 2>&1 | Out-String | Write-Host
if ($LASTEXITCODE -ne 0) { Fail 'aapt2 link failed' }
if (-not (Test-Path $BaseApk)) { Fail 'aapt2 did not produce base apk' }

# ---------------------------------------------------------------- d8 -> classes.dex
Step 'd8: dex the compiled classes'
& $JarTool cf $ClassesJar -C $ClassesDir . 2>&1 | Out-String | Write-Host
if ($LASTEXITCODE -ne 0) { Fail 'jar failed' }
& $D8 --lib $AndroidJar --min-api 26 --release --output $DexDir $ClassesJar $KotlinStdlib 2>&1 | Out-String | Write-Host
if ($LASTEXITCODE -ne 0) { Fail 'd8 failed' }
$dexFile = Join-Path $DexDir 'classes.dex'
if (-not (Test-Path $dexFile)) { Fail 'd8 did not produce classes.dex' }
Info "classes.dex: $((Get-Item $dexFile).Length) bytes"

# ---------------------------------------------------------------- assemble apk
Step 'Assembling APK (base + classes.dex)'
Copy-Item $BaseApk $WithDexApk -Force
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$zip = [System.IO.Compression.ZipFile]::Open($WithDexApk, [System.IO.Compression.ZipArchiveMode]::Update)
try {
    $existing = $zip.GetEntry('classes.dex')
    if ($existing) { $existing.Delete() }
    $entry = $zip.CreateEntry('classes.dex', [System.IO.Compression.CompressionLevel]::NoCompression)
    # Fixed timestamp so repeated builds of the same sources produce the same APK hash.
    $entry.LastWriteTime = [DateTimeOffset]::new(2026, 12, 12, 0, 0, 0, [TimeSpan]::Zero)
    $stream = $entry.Open()
    try {
        $bytes = [System.IO.File]::ReadAllBytes($dexFile)
        $stream.Write($bytes, 0, $bytes.Length)
    } finally { $stream.Dispose() }
} finally { $zip.Dispose() }

Step 'zipalign 4 (and page-align native libs)'
& $ZipAlign -p -f 4 $WithDexApk $AlignedApk 2>&1 | Out-String | Write-Host
if ($LASTEXITCODE -ne 0) { Fail 'zipalign failed' }

# ---------------------------------------------------------------- signing
Step 'Preparing debug keystore'
if (-not (Test-Path $Keystore)) {
    New-Item -ItemType Directory -Force -Path (Split-Path $Keystore) | Out-Null
    & $Keytool -genkeypair -v -keystore $Keystore -storepass android -keypass android `
        -alias androiddebugkey -keyalg RSA -keysize 2048 -validity 10000 `
        -dname 'CN=Android Debug,O=Android,C=US' 2>&1 | Out-String | Write-Host
    if ($LASTEXITCODE -ne 0) { Fail 'keytool failed' }
} else {
    Info "using existing keystore: $Keystore"
}

Step 'apksigner: sign with the debug key'
& $ApkSigner sign --ks $Keystore --ks-pass 'pass:android' --key-pass 'pass:android' `
    --ks-key-alias androiddebugkey --out $SignedApk $AlignedApk 2>&1 | Out-String | Write-Host
if ($LASTEXITCODE -ne 0) { Fail 'apksigner sign failed' }

# ---------------------------------------------------------------- verification
Step 'Verifying signature'
$verify = & $ApkSigner verify --verbose --print-certs $SignedApk 2>&1 | Out-String
Write-Host $verify
if ($LASTEXITCODE -ne 0) { Fail 'apksigner verify failed' }

Step 'Verifying manifest / badging'
$badging = & $Aapt2 dump badging $SignedApk 2>&1 | Out-String
Write-Host $badging
if ($LASTEXITCODE -ne 0) { Fail 'aapt2 dump badging failed' }
foreach ($expected in @('package: name=''com.amerhwitat.chimera.mobile''', 'sdkVersion:''26''', 'targetSdkVersion:''36''')) {
    if ($badging -notmatch [regex]::Escape($expected)) { Fail "badging missing: $expected" }
}

Step 'Verifying APK contents'
$zipCheck = [System.IO.Compression.ZipFile]::OpenRead($SignedApk)
try {
    $names = $zipCheck.Entries | ForEach-Object { $_.FullName }
} finally { $zipCheck.Dispose() }
foreach ($required in @('AndroidManifest.xml', 'classes.dex', 'resources.arsc', 'assets/voiceconnect.html')) {
    if ($names -notcontains $required) { Fail "APK missing $required" }
}
Info ("entries: " + ($names.Count))

Step 'Verifying classes.dex contains the app classes'
$tmpDexDir = Join-Path $Build 'dexcheck'
if (Test-Path $tmpDexDir) { Remove-Item $tmpDexDir -Recurse -Force }
New-Item -ItemType Directory -Force -Path $tmpDexDir | Out-Null
Add-Type -AssemblyName System.IO.Compression.FileSystem
[System.IO.Compression.ZipFile]::ExtractToDirectory($SignedApk, $tmpDexDir)
$dexDump = & $DexDump (Join-Path $tmpDexDir 'classes.dex') 2>&1 | Out-String
foreach ($clazz in @('MainActivity', 'VoiceConnectActivity', 'HttpEngine', 'Diagnostics', 'VoicePolicy', 'PublicAddress')) {
    if ($dexDump -notmatch [regex]::Escape($clazz)) { Fail "classes.dex does not reference $clazz" }
}
Info 'classes.dex contains the expected activities and engine classes'
Remove-Item $tmpDexDir -Recurse -Force

# ---------------------------------------------------------------- evidence
Step 'Writing build evidence'
$apkHash = (Get-FileHash -Algorithm SHA256 $SignedApk).Hash.ToLowerInvariant()
$apkSize = (Get-Item $SignedApk).Length
$dexHash = (Get-FileHash -Algorithm SHA256 $dexFile).Hash.ToLowerInvariant()
$baseHash = (Get-FileHash -Algorithm SHA256 $BaseApk).Hash.ToLowerInvariant()
$finishedAt = Get-Date
$duration = [int]($finishedAt - $startedAt).TotalSeconds
$jvmStatus = if ($SkipTests) { 'SKIPPED (-SkipTests)' } else { 'PASS (see console output above)' }

$lines = @(
    'Chimera II OS / Koronos Mobile APK build evidence',
    '================================================',
    "built_at_utc      : $($finishedAt.ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ'))",
    "duration_seconds  : $duration",
    "host              : $env:COMPUTERNAME ($([System.Environment]::OSVersion.VersionString))",
    "java_runtime      : $javaVersionShort",
    "kotlinc           : 2.4.21 ($KotlinHome)",
    "sdk               : $Sdk",
    "build_tools       : $BuildTools",
    "android_jar       : $AndroidJar",
    "json_jar_sha256   : $((Get-FileHash -Algorithm SHA256 $JsonJar).Hash.ToLowerInvariant())",
    '',
    "application_id    : com.amerhwitat.chimera.mobile",
    "version_name      : 0.4.0",
    "version_code      : 4",
    "min_sdk           : 26",
    "target_sdk        : 36",
    '',
    "apk               : $(Split-Path -Leaf $SignedApk)",
    "apk_bytes         : $apkSize",
    "apk_sha256        : $apkHash",
    "base_apk_sha256   : $baseHash",
    "classes_dex_bytes : $((Get-Item $dexFile).Length)",
    "classes_dex_sha256: $dexHash",
    '',
    "jvm_self_test     : $jvmStatus",
    "voice_js_check    : $voiceJsStatus",
    'signature         : debug key (androiddebugkey), not a production release key',
    '',
    'NOT VERIFIED on this host:',
    '  - installation and launch on a physical Android device (none attached)',
    '  - runtime public-IP lookup, diagnostics and search on a real network',
    '  - WebRTC self-test inside Android WebView (no device, no emulator)',
    '  - VoiceConnect against a real operator wss:// server (none configured)',
    '  - system-wide VPN (this build ships an app-level proxy, not a VpnService tunnel)'
)
$utf8NoBom = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllLines($Evidence, [string[]]$lines, $utf8NoBom)

Write-Host ''
Write-Host '=========================================' -ForegroundColor Green
Write-Host ' BUILD OK' -ForegroundColor Green
Write-Host " APK     : $SignedApk"
Write-Host " bytes   : $apkSize"
Write-Host " sha256  : $apkHash"
Write-Host " evidence: $Evidence"
Write-Host '=========================================' -ForegroundColor Green
