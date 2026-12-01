// Run only through scripts/test-finance-overview-browser.py in its private namespace.
import assert from 'node:assert/strict'
import { readFile, writeFile } from 'node:fs/promises'
import { createServer } from 'node:http'
import vm from 'node:vm'
import { createRequire } from 'node:module'
import { resolve, extname } from 'node:path'
const require = createRequire('/harness/package.json')


// Reuse only the existing, deterministic constant fixture blocks, never test bodies.
async function fixtures(file, start, end, names) {
  const text = await readFile(file, 'utf8')
  assert.equal(text.split(start).length, 2)
  const block = text.slice(text.indexOf(start), end ? text.indexOf(end) : undefined)
    .replace(/^(export )?const (\w+): [^=\n]+ =/gm, 'const $2 =')
    .replace(" as FinanceShadowCatalog['predictions'][number]['state']", '')
  return JSON.parse(vm.runInNewContext(`${block}\nJSON.stringify({${names.join(',')}})`, {}, { timeout: 1000 }))
}
const obs = await fixtures('src/finance/FinanceObservation.test.tsx', 'const empty:', 'const setResearchOpen',
  ['empty', 'overviewFixture', 'featureFixture', 'backupFixture', 'riskStatusFixture', 'riskEvaluationFixture',
   'schedulerFixture', 'governorFixture', 'operationsFixture'])
const data = await fixtures('src/finance/FinanceAnalysisResults.test.tsx', 'const date =', 'const choose =',
  ['backtests', 'backtest', 'hypotheses', 'experiment', 'history', 'robustness', 'evaluation', 'shadow'])
const { learningFixture } = await fixtures('src/finance/financeLearningFixture.ts', 'const at =', null, ['learningFixture'])
learningFixture.sessions[0].attempts[0].rationale = '<img src=x onerror="window.fixtureXss=true"> synthetic text'
learningFixture.sessions[0].attempts[0].source.marketRevisionIds = ['synthetic-long-' + 'abcdef'.repeat(60)]
obs.empty.generatedAtUtc = '2026-11-30T10:00:00Z'
obs.empty.dataKind = 'syntheticFixture'
obs.empty.watchlist.push({ ...obs.empty.watchlist[0], instrumentId:'SYNTHETIC:ONE', symbol:'SYNTHETIC',
  displayName:'Synthetic fixture only', price:100, currency:'USD', dailyChangePercent:-1,
  observedAtUtc:'2026-11-30T10:00:00Z', freshness:'stale', dataKind:'syntheticFixture' })
let scenario = 'normal'
const failures = [], requests = [], checks = []
const diagnostics = []
let step = 'startup', failureCount = 0, requestCount = 0
const bounded = (items, value) => { items.push(value); if (items.length > 40) items.shift() }
const fail = value => { failureCount++; bounded(failures, String(value).slice(0, 500)) }
const routes = {
  observation: obs.empty, overview: obs.overviewFixture, features: obs.featureFixture,
  backups: obs.backupFixture, 'risk/status': obs.riskStatusFixture, 'risk/evaluations': [obs.riskEvaluationFixture],
  'research/scheduler/status': obs.schedulerFixture, 'research/governor/status': obs.governorFixture,
  'research/operations/status': obs.operationsFixture, 'research/autonomous': data.hypotheses,
  'research/autonomous/experiments': data.history, robustness: data.robustness,
  'robustness/evaluation-one': data.evaluation, 'shadow/scorecard': data.shadow,
  backtests: data.backtests, 'research/learning': learningFixture,
  'research/autonomous/runs/research-one': { runId: 'research-one', state: 'failed',
    failureReason: 'research.run.interruptedBeforeCompletion', recoveryStatus: 'RECOVERED_AFTER_RESTART', experiments: [data.experiment] },
}
// SettingsContracts.ThemeSetting: configured=false would cause ThemeProvider to PUT.
const theme = { theme: 'obsidian-gold', configured: true }
function fixtureResponse(url) {
  if (url.pathname === '/api/v1/settings/theme') {
    assert.equal(url.search, '')
    return [200, theme]
  }
  const prefix = '/api/v1/modules/finance/'
  assert(url.pathname.startsWith(prefix), 'Unexpected fixture route: '+url.pathname)
  const key = url.pathname.slice(prefix.length)
  const queries = {
    'risk/evaluations': { limit: '50' },
    features: { instrumentId: obs.featureFixture.instrumentId, featureId: 'sma.20', limit: '260' },
    'research/autonomous/experiments': { hypothesis: 'h-one', offset: '0', limit: '25' },
  }
  assert.deepEqual([...url.searchParams].sort(), Object.entries(queries[key] ?? {}).sort(), 'Unexpected fixture query')
  if (key === 'backtests/one' || key === 'backtests/two') {
    const id = key.split('/')[1]
    return [200, { ...data.backtest, runId: scenario === 'mismatch' ? 'wrong-id' : id, checksum: `hash-${id}` }]
  }
  assert(Object.hasOwn(routes, key), 'Unexpected fixture route: '+url.pathname)
  if (scenario === 'error' && ['research/learning', 'observation'].includes(key))
    return [503, { type: 'about:blank', title: 'Synthetic unavailable', status: 503 }]
  if (scenario === 'empty' && key === 'observation') return [200, { ...obs.empty, watchlist: [] }]
  if (scenario === 'empty' && key === 'research/learning') return [200, { ...learningFixture, sessions: [] }]
  if (scenario === 'empty' && key === 'backtests') return [200, { ...data.backtests, runs: [] }]
  return [200, routes[key]]
}
if (process.argv.includes('--check-fixtures')) {
  const response = path => fixtureResponse(new URL(path, 'http://127.0.0.1'))
  const finance = path => response('/api/v1/modules/finance/'+path)
  assert.deepEqual(response('/api/v1/settings/theme'), [200, { theme: 'obsidian-gold', configured: true }])
  for (const run of data.backtests.runs) {
    const [, result] = finance('backtests/'+run.runId)
    assert.equal(result.runId, run.runId); assert.equal(result.checksum, run.checksum)
  }
  assert.equal(data.backtests.runs.length, 2)
  assert.deepEqual(data.shadow.predictions.map(p => p.state),
    ['pending', 'evaluated', 'invalidated', 'insufficientData', 'missedProspectiveWindow'])
  assert.equal(learningFixture.sessions[0].attempts.length, 2)
  assert(Object.values(obs.empty.safety).filter(v => typeof v === 'boolean').every(v => v === false))
  assert.equal(obs.empty.watchlist.filter(p => p.price !== null).length, 1)
  const [, history] = finance('research/autonomous/experiments?hypothesis=h-one&offset=0&limit=25')
  assert(history.experiments.every(e => e.hypothesisId === 'h-one'))
  assert.equal(data.experiment.robustnessEvaluationId, data.evaluation.evaluationId)
  assert.equal(data.robustness.evaluations[0].checksum, data.evaluation.checksum)
  for (const path of ['backtests/unknown', 'backtests/one/extra', 'unknown',
    'research/autonomous/experiments?hypothesis=h-two&offset=0&limit=25']) assert.throws(() => finance(path))
  assert.throws(() => response('/api/v1/settings/unknown'))
  scenario = 'mismatch'; assert.equal(finance('backtests/one')[1].runId, 'wrong-id')
  scenario = 'error'; assert.equal(finance('observation')[0], 503); assert.equal(finance('research/learning')[0], 503)
  scenario = 'empty'
  assert.deepEqual(finance('observation')[1].watchlist, [])
  assert.deepEqual(finance('research/learning')[1].sessions, [])
  assert.deepEqual(finance('backtests')[1].runs, [])
  console.log('PASS: fixture contracts and negative routes; browser NOT RUN')
  process.exit(0)
}
const { default: puppeteer } = await import(require.resolve('puppeteer'))
function reply(res, status, value, type = status >= 400 ? 'application/problem+json' : 'application/json') {
  res.writeHead(status, { 'Content-Type': type, 'Cache-Control': 'no-store' })
  res.end(['application/json', 'application/problem+json'].includes(type) ? JSON.stringify(value) : value)
}
// Public, fixture-only value; never read or use a real access token.
const fixtureCode = 'synthetic-browser-test-only-'.repeat(2)
const server = createServer(async (req, res) => {
  try {
    assert.equal(req.method, 'GET')
    assert.equal(req.headers.cookie, undefined)
    const url = new URL(req.url, 'http://127.0.0.1')
    if (url.pathname.startsWith('/api/v1/modules/finance/')) {
      if (req.headers.authorization !== `Bearer ${fixtureCode}`) return reply(res, 401, { title: 'Synthetic access denied' })
    } else assert(req.headers.authorization === undefined, 'Unexpected authorization outside Finance')
    if (url.pathname.startsWith('/api/')) {
      const request = { path: url.pathname, scenario }
      requestCount++; bounded(requests, request)
      const [status, value] = fixtureResponse(url)
      request.status = status
      return reply(res, status, value)
    }
    const file = resolve('dist', url.pathname === '/' ? 'index.html' : '.'+url.pathname)
    assert(file.startsWith(resolve('dist')+'/'))
    const mime = { '.html':'text/html', '.js':'text/javascript', '.css':'text/css', '.png':'image/png', '.svg':'image/svg+xml', '.webmanifest':'application/manifest+json' }
    reply(res, 200, await readFile(file), mime[extname(file)] || 'application/octet-stream')
  } catch (error) { fail(error); reply(res, 500, {}) }
})
let browser
try {
  await new Promise((ok, reject) => { server.once('error', reject); server.listen(0, '127.0.0.1', ok) })
  const origin = `http://127.0.0.1:${server.address().port}`
  browser = await puppeteer.launch({ executablePath: process.env.BROWSER_BINARY, headless: true, pipe: true,
    args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-background-networking', '--no-first-run'] })
  for (const [width, height] of [[1440,900], [390,844], [320,568]]) {
    scenario = 'normal'
    // Fresh storage per viewport; retain localStorage across reloads within its journey.
    const context = await browser.createBrowserContext()
    const page = await context.newPage()
    await page.setViewport({ width, height })
    page.setDefaultTimeout(15000)
    await page.setCacheEnabled(false)
    await page.setBypassServiceWorker(true)
    page.on('pageerror', fail)
    page.on('requestfailed', request => bounded(diagnostics, {
      event: 'requestfailed', path: new URL(request.url()).origin === origin ? new URL(request.url()).pathname : 'external',
      reason: request.failure()?.errorText, step,
    }))
    await page.setRequestInterception(true)
    page.on('request', request => {
      const local = new URL(request.url()).origin === origin
      if (!local) fail('External request blocked')
      void (local ? request.continue() : request.abort()).catch(fail)
    })
    await page.evaluateOnNewDocument(() => {
      localStorage.setItem('bigbrain.dashboard.preferences.v2', JSON.stringify({ version:2, activeView:'finance', views:{} }))
    })
    const navigate = async (reload = false) => {
      step = `${width}:${scenario}:${reload ? 'reload' : 'goto'}`
      // Startup/background refreshes need not become idle for the Finance DOM to be ready.
      if (reload) await page.reload({ waitUntil: 'domcontentloaded' })
      else await page.goto(origin, { waitUntil: 'domcontentloaded' })
      if (!reload) {
        await page.waitForSelector('#finance-access-code', { visible: true })
        assert.equal(await page.$('#analysis-results-title'), null, 'Finance must initially be locked')
        await page.type('#finance-access-code', 'invalid-fixture-code-'.repeat(3))
        await page.click('#finance-access-code ~ button[type=submit]')
        await page.waitForFunction(() => document.body.innerText.includes('Åtkomstkoden godkändes inte.'))
        await page.$eval('#finance-access-code', input => input.select())
        await page.type('#finance-access-code', fixtureCode)
        await page.click('#finance-access-code ~ button[type=submit]')
      }
      await page.waitForSelector('main#finance #analysis-results-title', { visible: true })
      await page.waitForSelector('main#finance #finance-learning-title', { visible: true })
      assert.equal(await page.evaluate(async () =>
        (await navigator.serviceWorker.getRegistrations()).length), 0, 'Unexpected service worker')
    }
    await navigate()
    const visible = async text => {
      step = `${width}:${scenario}:visible:${text}`
      await page.waitForFunction(value => document.body.innerText.includes(value), {}, text)
    }
    const click = async text => {
      step = `${width}:${scenario}:click:${text}`
      const handle = await page.waitForFunction(value => [...document.querySelectorAll('button,summary')]
        .find(e => e.textContent.trim() === value && !e.disabled && e.getClientRects().length), {}, text)
      await handle.asElement().scrollIntoView(); await handle.asElement().click(); await handle.dispose()
    }
    const choose = async (id, value) => {
      step = `${width}:${scenario}:choose:${id}:${value}`
      await page.waitForSelector('#'+id)
      await page.focus('#'+id)
      // Actual keyboard selection, including native select behavior at mobile viewport sizes.
      const index = await page.$eval('#'+id, (e,v) => [...e.options].findIndex(o=>o.value===v), value)
      assert(index >= 0, `Missing option ${id}:${value}`)
      await page.keyboard.press('Home')
      for (let n=0;n<index;n++) await page.keyboard.press('ArrowDown')
      await page.keyboard.press('Enter')
      await page.waitForFunction((id,v)=>document.getElementById(id).value===v, {}, id, value)
    }
    const layout = async name => {
      step = `${width}:${scenario}:layout:${name}`
      assert.equal(failureCount, 0, JSON.stringify(failures))
      assert(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth+1), `Horizontal overflow ${width}:${name}`)
      await page.screenshot({ path:`/results/${width}-${name}.png`, fullPage:true })
      checks.push({width,height,case:name,status:'PASS'})
    }
    await visible('Analysresultat')
    await visible('Lärande och utvärdering')
    await visible('1 av 2 konfigurerade instrument'); await visible('Prisobservation saknas'); await layout('coverage')
    await choose('analysis-kind','historical')
    await choose('analysis-backtest','one'); await visible('-10.00 %'); await layout('historical-one')
    await choose('analysis-backtest','two'); await click('Källa och resultatidentitet'); await visible('hash-two'); await layout('historical-two')
    scenario='mismatch'; await click('Uppdatera strategiresultat'); await visible('Kunde inte läsa strategiresultat'); await layout('mismatched-result')
    scenario='normal'; await click('Försök igen: strategiresultat'); await visible('hash-two')
    await page.waitForFunction(()=>!document.body.innerText.includes('Visar senast hämtade strategiresultat'))
    await choose('analysis-kind','hypothesis'); await choose('analysis-hypothesis','h-one')
    await choose('analysis-experiment','e-one'); await click('Urval, kostnadskänslighet och källor')
    await visible('evaluation-one'); await layout('hypothesis')
    await click('Bevarade forskningskörningar'); await choose('analysis-research-run','research-one')
    await visible('RECOVERED_AFTER_RESTART'); await layout('retained-run')
    await choose('analysis-kind','prospective')
    for (let i=0;i<5;i++) {
      await choose('analysis-prediction',`shadow-${i}`)
      const summary = await page.waitForSelector('article[aria-label="Vald prospektiv post"] details', { visible: true })
      if (!await summary.evaluate(e=>e.open)) await click('Prospektiv källevidens')
      await summary.dispose()
      await visible(`shadow-${i}`); await layout('prospective-'+i)
    }
    await click('Visa forskningsminne'); await choose('learning-session','session-one'); await choose('learning-attempt','1')
    await visible('-4.00 %'); await visible('Otillräckligt underlag'); await visible('<img src=x')
    assert.equal(await page.evaluate(()=>window.fixtureXss), undefined)
    await click('Plan och källidentiteter'); await visible('synthetic-long-'); await layout('learning-one')
    await choose('learning-attempt','2'); await visible('Inget användbart förslag')
    await visible('kausal användning eller förbättring är inte belagd'); await layout('learning-two')
    scenario='error'; await click('Uppdatera forskningsminne'); await visible('Visar senast hämtade forskningsminne')
    await visible('Kunde inte läsa forskningsminne'); await layout('stale')
    scenario='normal'; await click('Försök igen: forskningsminne'); await click('Tider och exakt indata'); await visible('input-two')
    await page.waitForFunction(()=>!document.body.innerText.includes('Visar senast hämtade forskningsminne'))
    scenario='error'; await navigate(true); await visible('Visar senast hämtade data')
    await visible('Uppdatering misslyckades'); await visible('1 av 2 konfigurerade instrument'); await layout('reopen-cache')
    scenario='empty'; await navigate(true)
    await visible('Inga konfigurerade instrument i underlaget.'); await choose('analysis-kind','historical'); await visible('Inga historiska strategiresultat finns.'); await click('Visa forskningsminne')
    await visible('Inga ändliga, historiska eller återkommande forskningssessioner'); await layout('empty')
    await context.close()
  }
  assert.equal(failureCount, 0, JSON.stringify(failures))
  await writeFile('/results/result.json',JSON.stringify({status:'PASS',layer:'production-Web + fixture HTTP only',checks,requestCount,requests,diagnostics},null,2))
} catch (error) {
  const result = {status:'FAIL',layer:'production-Web + fixture HTTP only',checks,step,scenario,
    failureCount,failures,requestCount,requests,diagnostics,error:String(error).slice(0, 1000)}
  await writeFile('/results/result.json',JSON.stringify(result,null,2))
  console.error(JSON.stringify({status:result.status,step,scenario,failureCount,failures,error:result.error}))
  process.exitCode = 1
} finally {
  await browser?.close()
  server.close()
}
