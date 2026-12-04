# Bootstrap only: the probe and every product process run as a non-admin user.
param([Parameter(Mandatory=$true)][string]$Python,[Parameter(Mandatory=$true)][string]$Work,[Parameter(Mandatory=$true)][string]$Workspace,[string]$Volume='', [ValidateSet('installed','exchange','edges','codec','recovery','012-space')][string]$Mode='installed', [string]$Inputs='')
function Get-Smm011ExchangeResults([string]$Root) {
 $outputs=@(Get-ChildItem -Directory $Root)
 if ($outputs.Count -ne 3) {throw 'Missing consumer results'}
 foreach ($directory in $outputs) {
  # Each consumer also has facility/result.json. Only its direct business
  # result is the archive-exchange receipt, not every nested result file.
  $file=Get-Item (Join-Path $directory.FullName 'result.json') -ErrorAction Stop
  if ((Get-Content $file.FullName -Raw|ConvertFrom-Json).status -ne 'passed') {throw 'Consumer did not pass'}
  $file
 }
}
$ErrorActionPreference='Stop'
$name='Smm011'+[guid]::NewGuid().ToString('N').Substring(0,10)
$password='Smm!'+[guid]::NewGuid().ToString('N')+'9aA'
$created=$false;$child=$null;$startedSecondary=$false;$timezonePolicyChanged=$false;$timezoneOriginal=$null
$report=@{purpose='011 installed acceptance ordinary Windows account';user=$name;status='failed'}
New-Item -ItemType Directory -Force -Path $Work|Out-Null
try {
 $secure=ConvertTo-SecureString $password -AsPlainText -Force
 New-LocalUser -Name $name -Password $secure -AccountNeverExpires|Out-Null;$created=$true
 Add-LocalGroupMember -SID 'S-1-5-32-545' -Member $name
 $account=$env:COMPUTERNAME+'\'+$name
 # Isolated CI timezone probe needs this single user right, not membership
 # in Administrators. Preserve all original holders and restore in finally.
 if ($Mode -eq 'installed') {
  if ($env:GITHUB_ACTIONS -ne 'true') {throw 'Timezone bootstrap requires an isolated CI host'}
  $timezoneOriginal=(& tzutil.exe /g|Out-String).Trim()
  $policy=Join-Path $Work 'rights-before.inf'
  & secedit.exe /export /cfg $policy /areas USER_RIGHTS /quiet
  if ($LASTEXITCODE -ne 0) {throw 'Cannot export original timezone policy'}
  $line=@(Get-Content $policy|Where-Object {$_ -match '^SeTimeZonePrivilege\s*='})
  if ($line.Count -ne 1) {throw 'Missing or ambiguous original timezone policy'}
  $timezoneRight=$line[0]
  $sid=(Get-LocalUser -Name $name).SID.Value
  function Write-TimezoneTemplate($path,$right) {
   @('[Unicode]','Unicode=yes','[Version]','signature="$CHICAGO$"','Revision=1','[Privilege Rights]',$right)|Set-Content -Encoding Unicode $path
  }
  $restorePolicy=Join-Path $Work 'timezone-restore.inf'
  Write-TimezoneTemplate $restorePolicy $timezoneRight
  $grantPolicy=Join-Path $Work 'timezone-grant.inf'
  Write-TimezoneTemplate $grantPolicy ($timezoneRight+',*'+$sid)
  $timezonePolicyChanged=$true
  & secedit.exe /configure /db (Join-Path $Work 'timezone-grant.sdb') /cfg $grantPolicy /areas USER_RIGHTS /quiet
  if ($LASTEXITCODE -ne 0) {throw 'Cannot grant temporary timezone probe right'}
  $report.timezone_probe_right=@{sid=$sid;right='SeTimeZonePrivilege';administrator=$false}
 }
 & icacls.exe $Work /grant ($account+':(OI)(CI)M') /T|Out-Null
 if ($LASTEXITCODE -ne 0) {throw 'Task directory grant failed'}
 & icacls.exe $Workspace /grant ($account+':(OI)(CI)RX') /T|Out-Null
 if ($LASTEXITCODE -ne 0) {throw 'Source read grant failed'}
 $pythonRoot=Split-Path -Parent $Python
 & icacls.exe $pythonRoot /grant ($account+':(OI)(CI)RX') /T|Out-Null
 if ($LASTEXITCODE -ne 0) {throw 'Interpreter read grant failed'}
 $wheels=Join-Path $Work 'frozen-wheels'
 New-Item -ItemType Directory -Path $wheels -Force|Out-Null
 Copy-Item (Join-Path $Workspace 'dist/packages/*.whl') $wheels
 $wheelInputs=@()
 foreach ($file in Get-ChildItem $wheels -Filter '*.whl') {
  & icacls.exe $file.FullName /grant ($account+':R')|Out-Null
  if ($LASTEXITCODE -ne 0) {throw 'Frozen wheel read grant failed'}
  $wheelInputs+=@{name=$file.Name;sha256=(Get-FileHash $file.FullName -Algorithm SHA256).Hash.ToLower()}
 }
 $wheelInputs|ConvertTo-Json|Set-Content -Encoding UTF8 (Join-Path $Work 'input-wheels.json')
 $uv=(Get-Command uv).Source
 Copy-Item $uv (Join-Path $Work 'uv.exe')
 if ($Volume) {
  & icacls.exe $Volume /grant ($account+':(OI)(CI)M')|Out-Null
  if ($LASTEXITCODE -ne 0) {throw 'Bounded volume grant failed'}
 }
 if ($Inputs) {
  & icacls.exe $Inputs /grant ($account+':(OI)(CI)RX') /T|Out-Null
  if ($LASTEXITCODE -ne 0) {throw 'Exchange input read grant failed'}
 }
 # Child wrapper retains actual exit bytes and a business receipt; credentialed
 # Start-Process ExitCode is not reliable on every runner.
 $worker=Join-Path $Work 'ordinary-worker.ps1'
 $body=@'
$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$false
trap {$_|Out-String|Set-Content -Encoding UTF8 (Join-Path $PSScriptRoot 'worker-bootstrap.stderr');@{exit_code=1}|ConvertTo-Json|Set-Content -Encoding UTF8 (Join-Path $PSScriptRoot 'worker-exit.json');exit 1}
$env:PATH=$PSScriptRoot+';'+$env:PATH
$env:UV_CACHE_DIR=Join-Path $PSScriptRoot 'uv-cache'
$env:PYTHONUTF8='1';$env:PYTHONIOENCODING='utf-8'
$env:SMM011_BOUNDED_VOLUME='__VOLUME__'
$env:TMP=Join-Path $PSScriptRoot 'tmp';$env:TEMP=$env:TMP
New-Item -ItemType Directory -Force -Path $env:TMP|Out-Null
Set-Location $PSScriptRoot
if ('__MODE__' -eq '012-space') {
 & '__PYTHON__' -I -X utf8 '__REPO__\scripts\acceptance\feishu_incremental_space_installed.py' --wheels '__WHEELS__' --mount '__VOLUME__' --output (Join-Path $PSScriptRoot 'installed') *> (Join-Path $PSScriptRoot 'probe.log')
 $code=$LASTEXITCODE
} elseif ('__MODE__' -eq 'exchange') {
 & '__PYTHON__' -I -X utf8 '__REPO__\scripts\acceptance\feishu_storage_installed.py' --wheels '__WHEELS__' --suite environment --output (Join-Path $PSScriptRoot 'runtime') *> (Join-Path $PSScriptRoot 'probe.log')
 $code=$LASTEXITCODE
 if ($code -eq 0) {
  $producers=@(Get-ChildItem -Directory '__INPUTS__')
  if ($producers.Count -ne 3) {throw 'Expected exactly three producer archives'}
  foreach ($producer in $producers) {
   & '__PYTHON__' -I -X utf8 '__REPO__\scripts\acceptance\feishu_storage_exchange.py' --python (Join-Path $PSScriptRoot 'runtime/environment/Scripts/python.exe') --mode consume --input $producer.FullName --output (Join-Path $PSScriptRoot ('consumed/'+$producer.Name)) *> (Join-Path $PSScriptRoot ($producer.Name+'.log'))
   $code=$LASTEXITCODE
   if ($code -ne 0) {break}
  }
 }
} else {
$suite=if ('__MODE__' -in @('edges','codec','recovery')) {'__MODE__'} else {'all'}
& '__PYTHON__' -I -X utf8 '__REPO__\scripts\acceptance\feishu_storage_installed.py' --wheels '__WHEELS__' --suite $suite --output (Join-Path $PSScriptRoot 'installed') *> (Join-Path $PSScriptRoot 'probe.log')
$code=$LASTEXITCODE
if ($code -eq 0 -and '__MODE__' -eq 'installed') {
 & '__PYTHON__' -I -X utf8 '__REPO__\scripts\acceptance\feishu_storage_exchange.py' --python (Join-Path $PSScriptRoot 'installed/native/local-env/Scripts/python.exe') --mode produce --input (Join-Path $PSScriptRoot 'installed/native') --output (Join-Path $PSScriptRoot 'exchange') *> (Join-Path $PSScriptRoot 'exchange.log')
 $code=$LASTEXITCODE
}
}
@{exit_code=$code}|ConvertTo-Json|Set-Content -Encoding UTF8 (Join-Path $PSScriptRoot 'worker-exit.json')
exit $code
'@
 $body=$body.Replace('__PYTHON__',$Python.Replace("'","''")).Replace('__REPO__',$Workspace.Replace("'","''")).Replace('__WHEELS__',$wheels.Replace("'","''")).Replace('__VOLUME__',$Volume.Replace("'","''")).Replace('__MODE__',$Mode).Replace('__INPUTS__',$Inputs.Replace("'","''"))
 [IO.File]::WriteAllText($worker,$body,[Text.UTF8Encoding]::new($false))
 $startedSecondary=(Get-Service seclogon).Status -ne 'Running'
 if ($startedSecondary) {Start-Service seclogon}
 $credential=[Management.Automation.PSCredential]::new($account,$secure)
 $shell=(Get-Process -Id $PID).Path
 $child=Start-Process $shell -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File "'+$worker+'"') -Credential $credential -LoadUserProfile -WorkingDirectory $Work -PassThru -RedirectStandardOutput (Join-Path $Work 'ordinary-worker.stdout') -RedirectStandardError (Join-Path $Work 'ordinary-worker.stderr')
 $report.controller_pid=$child.Id
 if (!$child.WaitForExit(1800000)) {throw 'Ordinary business probe exceeded 30 minutes'}
 $ended=Get-Content (Join-Path $Work 'worker-exit.json') -Raw|ConvertFrom-Json
 if ($ended.exit_code -ne 0) {Get-Content (Join-Path $Work 'probe.log') -Tail 40;throw 'Ordinary probe failed; inspect probe.log'}
 $resultPath=if ($Mode -eq 'exchange') {'runtime/result.json'} else {'installed/result.json'}
 $result=Get-Content (Join-Path $Work $resultPath) -Raw|ConvertFrom-Json
 if ($Mode -eq 'exchange') {
  $consumed=@(Get-Smm011ExchangeResults (Join-Path $Work 'consumed'))
 }
 if ($result.status -ne 'passed') {throw 'No installed pass receipt'}
 if ($result.installed.user -ne $name) {throw 'Installed token belongs to a different account'}
 $report.status='passed';$report.installed=$result.installed
} catch {$report.error=$_.Exception.Message;throw}
finally {
 if ($child -and !$child.HasExited) {& taskkill.exe /PID $child.Id /T /F 2>&1|Out-Null}
 $remaining=@()
 foreach ($process in Get-CimInstance Win32_Process) {
  $owner=Invoke-CimMethod -InputObject $process -MethodName GetOwner -ErrorAction SilentlyContinue
  if ($owner.User -eq $name) {$remaining+=$process.ProcessId;& taskkill.exe /PID $process.ProcessId /T /F 2>&1|Out-Null}
 }
 $report.unexpected_remaining_pids=$remaining
 if ($timezonePolicyChanged) {
  & secedit.exe /configure /db (Join-Path $Work 'timezone-restore.sdb') /cfg $restorePolicy /areas USER_RIGHTS /quiet
  $report.timezone_policy_restored=$LASTEXITCODE -eq 0
  & tzutil.exe /s $timezoneOriginal
  $report.timezone_restored=$LASTEXITCODE -eq 0 -and ((& tzutil.exe /g|Out-String).Trim() -eq $timezoneOriginal)
 }
 # Remove name-bound grants while Windows can still resolve this account.
 # Deleting it first makes icacls fail even after all business paths passed.
 if ($created) {
  & icacls.exe $Workspace /remove:g ($env:COMPUTERNAME+'\'+$name) /T 2>&1|Out-Null
  $report.source_grant_removed=$LASTEXITCODE -eq 0
  Remove-LocalUser -Name $name -ErrorAction SilentlyContinue
 }
 if ($startedSecondary) {Stop-Service seclogon -ErrorAction SilentlyContinue}
 $report.account_absent=$null -eq (Get-LocalUser -Name $name -ErrorAction SilentlyContinue)
 $report|ConvertTo-Json -Depth 8|Set-Content -Encoding UTF8 (Join-Path $Work 'ordinary-controller.json')
 $password=$null
}
if (!$report.account_absent -or $remaining.Count -gt 0 -or !$report.source_grant_removed -or ($timezonePolicyChanged -and (!$report.timezone_policy_restored -or !$report.timezone_restored))) {throw 'Temporary account/process cleanup incomplete'}
