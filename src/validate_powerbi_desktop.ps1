[CmdletBinding(DefaultParameterSetName = 'Live')]
param(
    [Parameter(Mandatory, ParameterSetName = 'Live')] [ValidatePattern('^localhost:\d+$')] [string] $Server,
    [Parameter(Mandatory, ParameterSetName = 'Live')] [string] $Database,
    [Parameter(Mandatory, ParameterSetName = 'Live')] [string] $AdomdPath,
    [Parameter(Mandatory, ParameterSetName = 'DaxQueryView')] [string] $EmitDax
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$invariant = [System.Globalization.CultureInfo]::InvariantCulture
$checks = [System.Collections.Generic.List[object]]::new()

function Add-Check($Name, $Expression, $Expected, [decimal]$Tolerance = 0) {
    $checks.Add([pscustomobject]@{ Name = $Name; Expression = $Expression
            Expected = if ($null -eq $Expected) { $null } else { [decimal]::Parse([string]$Expected, $invariant) }
            Tolerance = $Tolerance })
}
function Percent([string]$Number) { return [decimal]::Parse($Number, $invariant) / 100 }
function Dax-String([string]$Value) { return '"' + $Value.Replace('"','""') + '"' }
function With-Filters([string]$Expression, [string[]]$Filters) {
    return "CALCULATE($Expression, " + ($Filters -join ', ') + ')'
}

$q01 = Import-Csv (Join-Path $root 'docs/sql_results/q01_portfolio_kpis.csv') | Select-Object -First 1
$q06 = Import-Csv (Join-Path $root 'docs/sql_results/q06_risk_by_term.csv')
$q14 = Import-Csv (Join-Path $root 'docs/sql_results/q14_loss_concentration_pareto.csv')
$q13 = Import-Csv (Join-Path $root 'docs/sql_results/q13_comparable_vintage_performance.csv')
$q18 = Import-Csv (Join-Path $root 'docs/sql_results/q18_combined_risk_segmentation.csv')
$q19 = Import-Csv (Join-Path $root 'docs/phase6_results/q19_development_policies.csv')
$q20 = Import-Csv (Join-Path $root 'docs/phase6_results/q20_holdout_policies.csv')

Add-Check 'KPI-01 issued loans' '[Issued loans]' $q01.total_loans
Add-Check 'KPI-02 requested principal' '[Requested principal]' $q01.requested_loan_amnt_usd
Add-Check 'KPI-03 funded principal' '[Funded principal]' $q01.funded_principal_usd
Add-Check 'KPI-04 outstanding principal' '[Outstanding principal]' $q01.out_prncp_usd
Add-Check 'KPI-05a snapshot charge-off share' '[Snapshot CO share]' (Percent $q01.snapshot_co_share_pct) 0.0000005
Add-Check 'KPI-06 Default status rate' '[Default status rate]' (Percent $q01.default_status_rate_pct) 0.000000005
Add-Check 'KPI-07 gross proxy' '[Gross loss proxy]' $q01.co_gross_loss_proxy_usd
Add-Check 'KPI-08 signed net proxy' '[Snapshot signed net loss]' $q01.co_net_loss_proxy_usd
Add-Check 'KPI-10 gross recovery rate' '[Gross recovery rate]' (Percent '10.8285') 0.0000005
Add-Check 'KPI-10 net recovery rate' '[Net recovery rate]' (Percent '9.0242') 0.0000005
Add-Check 'KPI-11 contractual weighted interest' '[Weighted contractual rate]' (Percent $q01.wavg_contractual_int_rate_pct) 0.0000005
Add-Check 'No blended development outcome rate' 'IF(ISBLANK([Development CO rate]), 1, 0)' 1
Add-Check 'US English issued-loan grouping' 'IF([Issued loans display] = "2,260,668", 1, 0)' 1
Add-Check 'US English compact funded USD' 'IF([Funded principal B display] = "$34.00B", 1, 0)' 1
Add-Check 'US English 2007 funded USD uses millions' 'IF(RIGHT(CALCULATE([Funded principal B display], TREATAS({2007}, ''Calendar''[Year])), 1) = "M", 1, 0)' 1
Add-Check 'US English compact loss proxy USD' 'IF([Snapshot signed net loss B display] = "$2.73B", 1, 0)' 1
Add-Check 'US English Default status precision' 'IF([Default status rate display] = "0.001769%", 1, 0)' 1
Add-Check 'Typed monthly axis includes every month' "DISTINCTCOUNT('Calendar'[Month date])" 139

foreach ($r in $q06) {
    $term = [int]$r.term_months
    $filters = @("TREATAS({$term}, 'Term'[Term])")
    Add-Check "$term-month term-slicer funded dollars" (With-Filters '[Funded principal]' $filters) $r.portfolio_funded_usd
    Add-Check "$term-month term-slicer loan count" (With-Filters '[Issued loans]' $filters) $r.portfolio_loans
    Add-Check "KPI-05b $term-month development" (With-Filters '[Development CO rate]' $filters) (Percent $r.dev_co_rate_pct) 0.0000005
    Add-Check "KPI-09 $term-month development" (With-Filters '[Development net loss rate]' $filters) (Percent $r.dev_net_loss_rate_pct) 0.0000005
}
$q12 = Import-Csv (Join-Path $root 'docs/sql_results/q12_yoy_origination_growth.csv')
$yr = $q12 | Where-Object issue_year -eq '2018'
Add-Check 'Year filter 2018 funded' (With-Filters '[Funded principal]' @("TREATAS({2018}, 'Calendar'[Year])")) $yr.funded_usd
foreach ($r in $q13 | Where-Object cohort_split -eq 'dev') {
    $filters = @("TREATAS({$($r.term_months)}, 'Term'[Term])", "TREATAS({$($r.issue_year)}, 'Vintage'[Year])")
    Add-Check "Vintage $($r.term_months)/$($r.issue_year) size" (With-Filters '[Vintage loans]' $filters) $r.total_loans
    Add-Check "Vintage $($r.term_months)/$($r.issue_year) rate" (With-Filters '[Vintage CO rate]' $filters) (Percent $r.dev_co_rate_pct_masked_holdout) 0.0000005
}
foreach ($r in $q14) {
    $filters = @("TREATAS({$(Dax-String $r.grade)}, 'Grade'[Grade])")
    Add-Check "KPI-12 grade $($r.grade) loss share" (With-Filters '[Grade loss share]' $filters) (Percent $r.loss_share_pct) 0.0000005
    Add-Check "KPI-12 grade $($r.grade) cumulative loss share" (With-Filters '[Grade cumulative loss share]' $filters) (Percent $r.cumulative_loss_share_pct) 0.0000005
}
foreach ($r in $q18 | Where-Object { $_.grade -eq 'A' -and $_.dti_band -eq '< 10%' }) {
    $filters = @("TREATAS({$($r.term_months)}, 'Term'[Term])", 'TREATAS({"A"}, ''Grade''[Grade])',
                 'TREATAS({"< 10%"}, ''DTI''[DTI])')
    Add-Check "Cross-filter grade A / DTI below 10 / $($r.term_months)-month size" (With-Filters '[Development loans]' $filters) $r.loans
    Add-Check "Cross-filter grade A / DTI below 10 / $($r.term_months)-month CO rate" (With-Filters '[Development CO rate]' $filters) (Percent $r.co_rate_pct) 0.0000005
}

$policyLabels = @{
    'retain_all'='Retain all'; 'grade_C'='Grades A–C'; 'grade_D'='Grades A–D'; 'grade_E'='Grades A–E'; 'grade_F'='Grades A–F'
    'dti_20'='DTI <20%'; 'dti_30'='DTI <30%'; 'grade_E_dti_30'='Grades A–E + DTI <30%'; 'grade_F_dti_30'='Grades A–F + DTI <30%'
}
foreach ($r in $q19) {
    $filters = @("TREATAS({$($r.term_months)}, 'Term'[Term])", "TREATAS({$(Dax-String $policyLabels[$r.policy])}, 'Scenario'[Scenario])")
    Add-Check "Q19 $($r.policy)/$($r.term_months) retained count" (With-Filters '[Dev Retained loans]' $filters) $r.retained_loans
    Add-Check "Q19 $($r.policy)/$($r.term_months) funded USD" (With-Filters '[Dev Retained funded USD]' $filters) $r.retained_funded_usd
    Add-Check "Q19 $($r.policy)/$($r.term_months) retained CO rate" (With-Filters '[Dev retained CO rate]' $filters) (Percent $r.retained_chargeoff_pct) 0.0000005
}
foreach ($r in $q20 | Where-Object policy -eq 'grade_E_dti_30') {
    $window = if ($r.evaluation_window -eq 'full') { 'Full year' } else { 'Through September' }
    # Include an unrelated development scenario filter to test holdout isolation.
    $filters = @("TREATAS({$($r.term_months)}, 'Term'[Term])", "TREATAS({$(Dax-String $window)}, 'Window'[Window])",
                 "TREATAS({$(Dax-String $policyLabels['grade_C'])}, 'Scenario'[Scenario])")
    Add-Check "KPI-13 locked $($r.term_months)/$window retained count" (With-Filters '[Locked Retained loans]' $filters) $r.retained_loans
    Add-Check "KPI-13 locked $($r.term_months)/$window funded USD" (With-Filters '[Locked Retained funded USD]' $filters) $r.retained_funded_usd
    Add-Check "KPI-14 locked $($r.term_months)/$window excluded loss" (With-Filters '[Locked Excluded signed loss USD]' $filters) $r.excluded_net_loss_proxy_usd
    Add-Check "KPI-15 locked $($r.term_months)/$window excluded Fully Paid" (With-Filters '[Locked Excluded fully paid]' $filters) $r.excluded_fully_paid
    Add-Check "KPI-15 locked $($r.term_months)/$window Fully Paid funding" (With-Filters '[Locked Excluded fully paid USD]' $filters) $r.excluded_fully_paid_funded_usd
    Add-Check "Q20 locked $($r.term_months)/$window retained CO rate" (With-Filters '[Locked retained CO rate]' $filters) (Percent $r.retained_chargeoff_pct) 0.0000005
    Add-Check "Q20 locked $($r.term_months)/$window baseline CO rate" (With-Filters '[Locked baseline CO rate]' $filters) (Percent $r.baseline_chargeoff_pct) 0.0000005
    Add-Check "Q20 locked $($r.term_months)/$window retained funding share" (With-Filters '[Locked funded retention]' $filters) (Percent $r.funded_retention_pct) 0.0000005
}

if ($PSCmdlet.ParameterSetName -eq 'DaxQueryView') {
    $vars = [System.Collections.Generic.List[string]]::new()
    $rows = [System.Collections.Generic.List[string]]::new()
    for ($i = 0; $i -lt $checks.Count; $i++) {
        $check = $checks[$i]
        $key = "Result$i"
        $expected = $check.Expected.ToString($invariant)
        $tolerance = $check.Tolerance.ToString($invariant)
        $vars.Add("VAR $key = " + $check.Expression)
        $rows.Add('    ROW("Check", '+(Dax-String $check.Name)+', "Actual", '+$key+', "Expected", '+$expected+
            ', "Passed", NOT ISBLANK('+ $key +') && ABS('+ $key +' - '+$expected+') <= '+$tolerance+')')
    }
    $groups = for ($i = 0; $i -lt $rows.Count; $i += 20) {
        '    UNION(' + ($rows[$i..([Math]::Min($i + 19, $rows.Count - 1))] -join (',' + [Environment]::NewLine)) + ')'
    }
    $content = @(
        'EVALUATE'
        $vars
        ('VAR BenchmarkChecks = UNION(' + ($groups -join (',' + [Environment]::NewLine)) + ')')
        'VAR Failures = FILTER(BenchmarkChecks, NOT [Passed])'
        'VAR PassedCount = COUNTROWS(FILTER(BenchmarkChecks, [Passed]))'
        'RETURN UNION(ROW("Check", "00 - Summary", "Actual", PassedCount, "Expected", COUNTROWS(BenchmarkChecks), "Passed", ISEMPTY(Failures)), Failures)'
        'ORDER BY [Check]'
    )
    $content | Set-Content -Encoding utf8 -LiteralPath $EmitDax
    Write-Output "Generated a native DAX Query View verification for $($checks.Count) approved cases."
    return
}

$assembly = [Reflection.Assembly]::LoadFrom((Resolve-Path -LiteralPath $AdomdPath).Path)
$connectionType = $assembly.GetExportedTypes() | Where-Object Name -eq 'AdomdConnection' | Select-Object -First 1
$connectionString = [System.Data.Common.DbConnectionStringBuilder]::new()
$connectionString['Data Source'] = $Server
$connectionString['Initial Catalog'] = $Database
$connection = [Activator]::CreateInstance($connectionType)
$connection.ConnectionString = $connectionString.ConnectionString
$evidence = [System.Collections.Generic.List[object]]::new()
try {
    $connection.Open()
    # Query bounded batches so an invalid measure is localized to a small query.
    for ($i = 0; $i -lt $checks.Count; $i += 12) {
        $batch = @($checks[$i..([Math]::Min($i + 11, $checks.Count - 1))])
        $expressions = for ($j = 0; $j -lt $batch.Count; $j++) { '"m' + $j + '", ' + $batch[$j].Expression }
        $cmd = $connection.CreateCommand()
        $cmd.CommandTimeout = 45
        $cmd.CommandText = "EVALUATE ROW(" + ($expressions -join ', ') + ")"
        try {
            $reader = $cmd.ExecuteReader()
        } catch {
            throw "DAX batch $i failed on $($batch.Name -join '; '): $($_.Exception.Message)"
        }
        try {
            if (-not $reader.Read()) { throw 'DAX returned no result' }
            for ($j = 0; $j -lt $batch.Count; $j++) {
                $check = $batch[$j]
                $actual = if ($reader.IsDBNull($j)) { $null } else { [Convert]::ToDecimal($reader.GetValue($j), $invariant) }
                if ($null -eq $actual -or [Math]::Abs($actual - $check.Expected) -gt $check.Tolerance) {
                    throw "$($check.Name): Desktop returned $actual, expected $($check.Expected)"
                }
                $evidence.Add([pscustomobject]@{ Check=$check.Name; Expected=[string]$check.Expected
                    Actual=[string]$actual; Tolerance=[string]$check.Tolerance })
            }
        } finally {
            $reader.Dispose()
            $cmd.Dispose()
        }
    }
} finally {
    $connection.Dispose()
}
$report = [ordered]@{ engine='Power BI Desktop local Analysis Services'; checked=$evidence.Count; status='PASS'; evidence=$evidence }
$report | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8 (Join-Path $root 'powerbi/desktop_reconciliation.json')
Write-Output "Power BI Desktop DAX: $($evidence.Count) benchmark and filter checks passed."
