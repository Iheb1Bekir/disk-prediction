# P01 - hands-free demonstration for the defence (Windows PowerShell 5.1+, Docker Desktop running).
# Runs a real pipeline (MapReduce on YARN, Iceberg, ML), the MR1 quality demo on YARN, Iceberg queries,
# shows the ML results and opens the web UIs and figures.   Usage: .\demo.ps1 [-Full] [-NoOpen]
param([switch]$Full, [switch]$NoOpen)
$ErrorActionPreference = 'Continue'
Set-Location $PSScriptRoot
$profileName = 'dev'
if ($Full) { $profileName = 'full' }
$run = 'demo' + $profileName + '-' + (Get-Date).ToUniversalTime().ToString('yyyyMMddTHHmmssZ')
$ref = 'full-20261202T202443Z'   # reference full-quarter run kept in results/

function Show-Step([string]$n, [string]$title) {
    Write-Host ''
    Write-Host ('#' * 80) -ForegroundColor Cyan
    Write-Host ("# DEMO $n - $title") -ForegroundColor Cyan
    Write-Host ('#' * 80) -ForegroundColor Cyan
}
function Stop-Demo([string]$what) {
    Write-Host "DEMO STOPPED: $what failed (exit code $LASTEXITCODE)" -ForegroundColor Red
    exit 1
}

$t0 = Get-Date
Show-Step '1/6' 'Start the Hadoop cluster (HDFS + YARN containers)'
docker compose up -d
if ($LASTEXITCODE -ne 0) { Stop-Demo 'docker compose up' }
docker compose ps --format 'table {{.Service}}\t{{.State}}\t{{.Ports}}'

Show-Step '2/6' "Full pipeline, profile $profileName, run $run (MR1 + MR2 on YARN, Iceberg, ML)"
docker compose run --rm -e PROFILE=$profileName -e RUN_ID=$run pipeline
if ($LASTEXITCODE -ne 0) { Stop-Demo 'pipeline' }

Show-Step '3/6' 'HDFS zones: immutable raw files, snapshot, versioned MapReduce outputs'
docker compose exec -T namenode hdfs dfs -ls /p01 /p01/raw /p01/raw/.snapshot "/p01/staging/mr1/$run" "/p01/staging/mr2/$run"

Show-Step '4/6' 'MR1 quality paths on YARN: absent column, malformed lines, duplicate, reference profiles'
docker compose run --rm --no-deps --entrypoint bash pipeline scripts/quality_demo_yarn.sh "quality-$run"
if ($LASTEXITCODE -ne 0) { Stop-Demo 'quality demo' }

Show-Step '5/6' 'Iceberg tables queried with Spark SQL (catalog lakehouse, namespace smart)'
$sql = "SET spark.sql.cli.print.header=true; " +
       "SHOW TABLES IN lakehouse.smart; " +
       "SELECT model, count(*) AS rows_, count(DISTINCT serial_number) AS disks FROM lakehouse.smart.silver_observations WHERE mr1_run_id = '$run' GROUP BY model ORDER BY model; " +
       "SELECT label_status, label, count(*) AS rows_ FROM lakehouse.smart.gold_features WHERE mr2_run_id = '$run' GROUP BY label_status, label ORDER BY label_status; " +
       "SELECT committed_at, snapshot_id, parent_id, operation, summary['added-records'] AS added_records FROM lakehouse.smart.silver_observations.snapshots ORDER BY committed_at DESC LIMIT 3"
docker compose run --rm --no-deps --entrypoint spark-sql pipeline -S -e $sql 2>$null
if ($LASTEXITCODE -ne 0) { Stop-Demo 'Iceberg queries' }

Show-Step '6/6' "Machine-learning results of the reference full-quarter run ($ref)"
Get-Content "results\runs\$ref\SUMMARY.md" | Select-String -Pattern '^\| (Model|---|baseline|random)' | ForEach-Object { $_.Line }
Write-Host ''
Get-Content "results\runs\$ref\ml\error_analysis.md"
Write-Host ''
Get-Content "results\runs\$ref\ml\risk_ranking_top25_2025-03-31.md" -TotalCount 18

$minutes = [math]::Round(((Get-Date) - $t0).TotalMinutes, 1)
Write-Host ''
Write-Host "DEMO COMPLETED in $minutes min - run $run : results\runs\$run , logs\$run" -ForegroundColor Green
if (-not $NoOpen) {
    Start-Process 'http://localhost:8088/cluster/apps'
    Start-Process 'http://localhost:9870/explorer.html#/p01'
    Start-Process (Resolve-Path "results\runs\$ref\ml\pr_curves.png")
    Start-Process (Resolve-Path "results\runs\$ref\ml\feature_importance.png")
    Start-Process (Resolve-Path 'docs\REPORT.md')
}
