param([string]$InputPath="build/sample",[string]$OutputPath="build/mr-sample",[int]$Reducers=4,[string]$Combine="true",[string]$Jdk=$env:BIKE_JDK)
$ErrorActionPreference="Stop"
if ($Combine -notin @('true','false')) {throw 'Combine must be true or false'}
Set-Location (Split-Path $PSScriptRoot)
if (!$Jdk) {$Jdk=$env:JAVA_HOME}
if (!$Jdk) {throw "Set BIKE_JDK to your JDK 11, 17 or 21 directory"}
if ($InputPath -eq 'build/sample' -and !(Test-Path 'build/sample/july.csv')) {
    New-Item -Type Directory -Force build/sample | Out-Null
    Get-Content data/csv/202507-citibike-tripdata_1.csv -First 2001 | Set-Content build/sample/july.csv -Encoding utf8NoBOM
}
New-Item -Type Directory -Force build/classes,"$env:TEMP/bike-hadoop" | Out-Null
& "$Jdk/bin/javac" --release 8 -Xlint:-options -encoding UTF-8 -cp "tools/*" -d build/classes src/BikeJobs.java
if ($LASTEXITCODE) {throw 'Compilation failed'}
& "$Jdk/bin/jar" cf build/bike.jar -C build/classes .
if ($LASTEXITCODE) {throw 'Packaging failed'}
& "$Jdk/bin/javac" -cp "build/bike.jar;tools/*" -d build scripts/WindowsLocal.java
if ($LASTEXITCODE) {throw 'Local launcher compilation failed'}
& gcc -shared "-I$Jdk/include" "-I$Jdk/include/win32" scripts/access.c -o build/access.dll
if ($LASTEXITCODE) {throw 'JNI compilation failed'}
$working=(Resolve-Path "$env:TEMP/bike-hadoop").Path.Replace('\','/')
& "$Jdk/bin/java" -Xmx950m "-Djava.io.tmpdir=$working" "-Dorg.slf4j.simpleLogger.defaultLogLevel=error" "-Dorg.slf4j.simpleLogger.log.org.apache.hadoop.mapred.LocalJobRunner=warn" -cp "build;build/bike.jar;tools/*" WindowsLocal "-Dfs.file.impl=com.globalmentor.apache.hadoop.fs.BareLocalFileSystem" "-Dmapreduce.framework.name=local" "-Dmapreduce.task.io.sort.mb=64" "-Dmapreduce.local.map.tasks.maximum=2" "-Dmapreduce.local.reduce.tasks.maximum=1" "-Dmapreduce.reduce.shuffle.input.buffer.percent=0.26" "-Dmapreduce.reduce.shuffle.merge.percent=0.62" "-Dhadoop.tmp.dir=$working" "-Dmapreduce.input.fileinputformat.split.minsize=67108864" "-Dbike.reducers=$Reducers" "-Dbike.combine=$Combine" $InputPath $OutputPath
if ($LASTEXITCODE) {throw 'Hadoop failed'}
