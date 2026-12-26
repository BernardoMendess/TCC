# ==============================================================================
# Validacao ponta a ponta da infraestrutura do Bloco 1 (Fuseki + Redis + CORS)
# Compativel com Windows PowerShell 5.1 (usa curl.exe nativo, pure ASCII).
#
# Execucao:
#   powershell -ExecutionPolicy Bypass -File .\fuseki\validar_infra.ps1
# ==============================================================================

$ErrorActionPreference = "Stop"

$FusekiUrl = if ($env:FUSEKI_PUBLIC_URL) { $env:FUSEKI_PUBLIC_URL } else { "http://localhost:3030" }
$RawDs     = if ($env:FUSEKI_DATASET_RAW) { $env:FUSEKI_DATASET_RAW } else { "financas-raw" }
$InfDs     = if ($env:FUSEKI_DATASET_INF) { $env:FUSEKI_DATASET_INF } else { "financas" }

function Wait-Fuseki {
    param([int]$TimeoutSeconds = 60)
    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        $code = & curl.exe -s -o NUL -w "%{http_code}" "$FusekiUrl/`$/ping"
        if ($LASTEXITCODE -eq 0 -and $code -eq "200") {
            Write-Host "  [OK] Fuseki /`$/ping -> HTTP $code"
            return
        }
        Start-Sleep -Seconds 2
    }
    throw "Fuseki nao respondeu HTTP 200 em /`$/ping dentro de ${TimeoutSeconds}s."
}

function Invoke-Sparql {
    param(
        [string]$Endpoint,
        [string]$Query
    )
    $encoded = [System.Uri]::EscapeDataString($Query)
    $raw = & curl.exe -sS -H "Accept: application/sparql-results+json" "${Endpoint}?query=${encoded}"
    if ($LASTEXITCODE -ne 0) {
        throw "Falha ao consultar $Endpoint"
    }
    return ($raw -join "`n")
}

function Assert-Eq {
    param($Actual, $Expected, [string]$Label)
    if ($Actual -ne $Expected) {
        throw "FALHA [$Label]: esperado '$Expected', obtido '$Actual'"
    }
    Write-Host "  [OK] $Label = $Actual"
}

Write-Host "=== 1. Healthcheck Fuseki, Web UI e Redis ==="
Wait-Fuseki
$uiCode = & curl.exe -s -o NUL -w "%{http_code}" "$FusekiUrl/"
Assert-Eq $uiCode "200" "Web UI HTTP status"
$redisPing = (& docker compose exec -T redis redis-cli PING).Trim()
Assert-Eq $redisPing "PONG" "Redis PING"

Write-Host "`n=== 2. Carga via Graph Store Protocol (PUT por Named Graph) ==="
$ontoCode = & curl.exe -sS -o NUL -w "%{http_code}" -X PUT `
    -H "Content-Type: text/turtle; charset=utf-8" `
    --data-binary "@ontologia/ontologia-tcc.ttl" `
    "$FusekiUrl/$RawDs/data?graph=http%3A%2F%2Ftcc.br%2Fgraph%2Fontologia"
Write-Host "  PUT ontologia -> HTTP $ontoCode"
if ($ontoCode -notin @("200", "201", "204")) { throw "Falha no PUT ontologia: HTTP $ontoCode" }

$testeCode = & curl.exe -sS -o NUL -w "%{http_code}" -X PUT `
    -H "Content-Type: text/turtle; charset=utf-8" `
    --data-binary "@ontologia/teste-minimo.ttl" `
    "$FusekiUrl/$RawDs/data?graph=http%3A%2F%2Ftcc.br%2Fgraph%2Fteste"
Write-Host "  PUT teste-minimo -> HTTP $testeCode"
if ($testeCode -notin @("200", "201", "204")) { throw "Falha no PUT teste-minimo: HTTP $testeCode" }

$qCount = @'
SELECT ?g (COUNT(*) AS ?n)
WHERE { GRAPH ?g { ?s ?p ?o } }
GROUP BY ?g
ORDER BY ?g
'@
$countJson = Invoke-Sparql "$FusekiUrl/$RawDs/sparql" $qCount
Write-Host "  Contagem por Named Graph:"
Write-Host $countJson

Write-Host "`n=== 3. Reinicio do Fuseki (recalcular InfModel) ==="
& docker compose restart fuseki | Out-Host
Start-Sleep -Seconds 3
Wait-Fuseki

$qDebt = @'
PREFIX fibo-fbc-fi-fi: <https://spec.edmcouncil.org/fibo/ontology/FBC/FinancialInstruments/FinancialInstruments/>
PREFIX tcc: <http://tcc.br/onto#>
SELECT ?x ?v
WHERE {
  ?x a fibo-fbc-fi-fi:DebtInstrument ;
     tcc:valorMonetario ?v .
}
ORDER BY ?x
'@

$qDebtSum = @'
PREFIX fibo-fbc-fi-fi: <https://spec.edmcouncil.org/fibo/ontology/FBC/FinancialInstruments/FinancialInstruments/>
PREFIX tcc: <http://tcc.br/onto#>
SELECT (COUNT(DISTINCT ?x) AS ?qtd) (SUM(?v) AS ?total)
WHERE {
  ?x a fibo-fbc-fi-fi:DebtInstrument ;
     tcc:valorMonetario ?v .
}
'@

$qIncome = @'
PREFIX fibo-fnd-oac-own: <https://spec.edmcouncil.org/fibo/ontology/FND/OwnershipAndControl/Ownership/>
PREFIX tcc: <http://tcc.br/onto#>
SELECT ?x ?v
WHERE {
  ?x a fibo-fnd-oac-own:Income ;
     tcc:valorMonetario ?v .
}
ORDER BY ?x
'@

Write-Host "`n=== 4. Teste 1 - Inferencia em /$InfDs/sparql ==="
$infDebtRaw = Invoke-Sparql "$FusekiUrl/$InfDs/sparql" $qDebt
$infDebt = $infDebtRaw | ConvertFrom-Json
Assert-Eq $infDebt.results.bindings.Count 2 "DebtInstrument inferidos em /$InfDs"
Write-Host $infDebtRaw

$infSumRaw = Invoke-Sparql "$FusekiUrl/$InfDs/sparql" $qDebtSum
$infSum = $infSumRaw | ConvertFrom-Json
Assert-Eq $infSum.results.bindings[0].qtd.value "2" "COUNT(DISTINCT DebtInstrument)"
Assert-Eq ([decimal]::Parse($infSum.results.bindings[0].total.value, [System.Globalization.CultureInfo]::InvariantCulture)) ([decimal]350.50) "SUM(valorMonetario) sem dupla contagem"
Write-Host $infSumRaw

$infIncRaw = Invoke-Sparql "$FusekiUrl/$InfDs/sparql" $qIncome
$infInc = $infIncRaw | ConvertFrom-Json
Assert-Eq $infInc.results.bindings.Count 1 "Income inferidos em /$InfDs"
Write-Host $infIncRaw

Write-Host "`n=== 5. Teste 2 - Contraste obrigatorio em /$RawDs/sparql (deve retornar 0) ==="
$rawDebtDefault = Invoke-Sparql "$FusekiUrl/$RawDs/sparql" $qDebt
$rawDebtDefaultObj = $rawDebtDefault | ConvertFrom-Json
Assert-Eq $rawDebtDefaultObj.results.bindings.Count 0 "DebtInstrument em /$RawDs (grafo padrao)"

$qDebtGraph = @'
PREFIX fibo-fbc-fi-fi: <https://spec.edmcouncil.org/fibo/ontology/FBC/FinancialInstruments/FinancialInstruments/>
PREFIX tcc: <http://tcc.br/onto#>
SELECT ?x ?v
WHERE {
  GRAPH ?g {
    ?x a fibo-fbc-fi-fi:DebtInstrument ;
       tcc:valorMonetario ?v .
  }
}
'@
$rawDebtGraph = Invoke-Sparql "$FusekiUrl/$RawDs/sparql" $qDebtGraph
$rawDebtGraphObj = $rawDebtGraph | ConvertFrom-Json
Assert-Eq $rawDebtGraphObj.results.bindings.Count 0 "DebtInstrument em /$RawDs (GRAPH ?g)"

Write-Host "`n=== 6. Teste 3 - Plano B (D4): Property path em /$RawDs/sparql ==="
$qDebtPath = @'
PREFIX fibo-fbc-fi-fi: <https://spec.edmcouncil.org/fibo/ontology/FBC/FinancialInstruments/FinancialInstruments/>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX tcc: <http://tcc.br/onto#>
SELECT ?x ?v
WHERE {
  GRAPH ?g1 {
    ?x a ?cls ;
       tcc:valorMonetario ?v .
  }
  GRAPH ?g2 {
    ?cls rdfs:subClassOf* fibo-fbc-fi-fi:DebtInstrument .
  }
}
ORDER BY ?x
'@
$pathRaw = Invoke-Sparql "$FusekiUrl/$RawDs/sparql" $qDebtPath
$pathObj = $pathRaw | ConvertFrom-Json
Assert-Eq $pathObj.results.bindings.Count 2 "DebtInstrument via property path em /$RawDs"
Write-Host $pathRaw

Write-Host "`n=== 7. Teste 4 - Efeito de owl:sameAs no reasoner ==="
$qSameAs = @'
PREFIX fibo-be-le-cb: <https://spec.edmcouncil.org/fibo/ontology/BE/LegalEntities/CorporateBodies/>
SELECT ?e WHERE { ?e a fibo-be-le-cb:StockCorporation } ORDER BY ?e
'@
$qSameAsDist = @'
PREFIX fibo-be-le-cb: <https://spec.edmcouncil.org/fibo/ontology/BE/LegalEntities/CorporateBodies/>
SELECT DISTINCT ?e WHERE { ?e a fibo-be-le-cb:StockCorporation } ORDER BY ?e
'@
$sameAsRaw = Invoke-Sparql "$FusekiUrl/$InfDs/sparql" $qSameAs
$sameAsDistRaw = Invoke-Sparql "$FusekiUrl/$InfDs/sparql" $qSameAsDist
$sameAsCount = ($sameAsRaw | ConvertFrom-Json).results.bindings.Count
$sameAsDistCount = ($sameAsDistRaw | ConvertFrom-Json).results.bindings.Count
Write-Host "  StockCorporation (sem DISTINCT): $sameAsCount linha(s)"
Write-Host $sameAsRaw
Write-Host "  StockCorporation (com DISTINCT): $sameAsDistCount linha(s)"
Write-Host $sameAsDistRaw

Write-Host "`n=== 8. Teste 5 - CORS (GET e preflight OPTIONS) ==="
$askEncoded = [System.Uri]::EscapeDataString("ASK { ?s ?p ?o }")
$corsGet = & curl.exe -sS -i -H "Origin: http://localhost:3000" "$FusekiUrl/$InfDs/sparql?query=$askEncoded"
$corsGetHeader = $corsGet | Select-String -Pattern "Access-Control-Allow-Origin"
Write-Host "  GET headers: $corsGetHeader"
if (-not $corsGetHeader) { throw "FALHA [CORS GET]: header Access-Control-Allow-Origin ausente" }

$corsOpt = & curl.exe -sS -i -X OPTIONS `
    -H "Origin: http://localhost:3000" `
    -H "Access-Control-Request-Method: POST" `
    -H "Access-Control-Request-Headers: content-type,accept" `
    "$FusekiUrl/$InfDs/sparql"
$corsOptHeader = $corsOpt | Select-String -Pattern "Access-Control-Allow-Origin"
Write-Host "  OPTIONS headers: $corsOptHeader"
if (-not $corsOptHeader) { throw "FALHA [CORS OPTIONS]: header Access-Control-Allow-Origin ausente" }

Write-Host "`n=== 9. Teste 6 - Persistencia TDB2 (down -> up -d sem recarga) ==="
& docker compose down | Out-Host
& docker compose up -d | Out-Host
Wait-Fuseki
$persistRaw = Invoke-Sparql "$FusekiUrl/$InfDs/sparql" $qDebt
$persistObj = $persistRaw | ConvertFrom-Json
Assert-Eq $persistObj.results.bindings.Count 2 "DebtInstrument persistido pos down/up"
Write-Host $persistRaw

Write-Host "`n=== VALIDACAO DO BLOCO 1 CONCLUIDA COM SUCESSO ==="
