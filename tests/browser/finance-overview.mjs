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
if (process.argv.includes('--check-fixtures')) {
  assert.equal(data.backtests.runs.length, 2)
  assert.equal(data.shadow.predictions.length, 5)
  assert.equal(learningFixture.sessions[0].attempts.length, 2)
  assert.equal(obs.empty.safety.liveTradingEnabled, false)
  console.log('PASS: fixture parsing only; browser NOT RUN')
  process.exit(0)
}
const { default: puppeteer } = await import(require.resolve('puppeteer'))
obs.empty.watchlist.push({ ...obs.empty.watchlist[0], instrumentId:'SYNTHETIC:ONE', symbol:'SYNTHETIC',
  displayName:'Synthetic fixture only', price:100, currency:'USD', dailyChangePercent:-1,
  observedAtUtc:'2026-11-30T10:00:00Z', freshness:'stale', dataKind:'syntheticFixture' })
let scenario = 'normal'
const failures = [], requests = [], checks = []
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
function reply(res, status, value, type = 'application/json') {
  res.writeHead(status, { 'Content-Type': type, 'Cache-Control': 'no-store' })
  res.end(type === 'application/json' ? JSON.stringify(value) : value)
}
const server = createServer(async (req, res) => {
  try {
    assert.equal(req.method, 'GET')
    assert.equal(req.headers.authorization, undefined)
    assert.equal(req.headers.cookie, undefined)
    const url = new URL(req.url, 'http://127.0.0.1')
    if (url.pathname.startsWith('/api/')) {
      requests.push(url.pathname)
      const key = url.pathname.replace('/api/v1/modules/finance/', '')
      if (scenario === 'error' && ['research/learning', 'observation'].includes(key)) return reply(res, 503, { title: 'Synthetic unavailable' })
      if (key.startsWith('backtests/')) {
        const id = key.split('/')[1]
        return reply(res, 200, { ...data.backtest, runId: scenario === 'mismatch' ? 'wrong-id' : id, checksum: `hash-${id}` })
      }
      if (scenario === 'empty' && key === 'observation') return reply(res, 200, { ...obs.empty, watchlist: [] })
      if (scenario === 'empty' && key === 'research/learning') return reply(res, 200, { ...learningFixture, sessions: [] })
      if (scenario === 'empty' && key === 'backtests') return reply(res, 200, { ...data.backtests, runs: [] })
      if (!(key in routes)) { failures.push('Unexpected fixture route: '+url.pathname); return reply(res, 404, {}) }
      return reply(res, 200, routes[key])
    }
    const file = resolve('dist', url.pathname === '/' ? 'index.html' : '.'+url.pathname)
    assert(file.startsWith(resolve('dist')+'/'))
    const mime = { '.html':'text/html', '.js':'text/javascript', '.css':'text/css', '.png':'image/png', '.svg':'image/svg+xml', '.webmanifest':'application/manifest+json' }
    reply(res, 200, await readFile(file), mime[extname(file)] || 'application/octet-stream')
  } catch (error) { failures.push(String(error)); reply(res, 500, {}) }
})
let browser
try {
  await new Promise((ok, reject) => { server.once('error', reject); server.listen(0, '127.0.0.1', ok) })
  const origin = `http://127.0.0.1:${server.address().port}`
  browser = await puppeteer.launch({ executablePath: process.env.BROWSER_BINARY, headless: true, pipe: true,
    args: ['--no-sandbox', '--disable-dev-shm-usage', '--disable-background-networking', '--no-first-run'] })
  for (const [width, height] of [[1440,900], [390,844], [320,568]]) {
    scenario = 'normal'
    const page = await browser.newPage()
    await page.setViewport({ width, height })
    page.on('pageerror', error => failures.push(String(error)))
    await page.setRequestInterception(true)
    page.on('request', request => {
      if (request.url().startsWith(origin+'/')) request.continue()
      else { failures.push('External request blocked'); request.abort() }
    })
    await page.evaluateOnNewDocument(() => {
      localStorage.setItem('bigbrain.dashboard.preferences.v2', JSON.stringify({ version:2, activeView:'finance', views:{} }))
    })
    await page.goto(origin, { waitUntil: 'networkidle0' })
    const visible = async text => {
      await page.waitForFunction(value => document.body.innerText.includes(value), {}, text)
    }
    const click = async text => {
      const handle = await page.waitForFunction(value => [...document.querySelectorAll('button,summary')]
        .find(e => e.textContent.trim() === value), {}, text)
      await handle.asElement().scrollIntoView(); await handle.asElement().click(); await handle.dispose()
    }
    const choose = async (id, value) => {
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
    await choose('analysis-kind','hypothesis'); await choose('analysis-hypothesis','h-one')
    await choose('analysis-experiment','e-one'); await click('Urval, kostnadskänslighet och källor')
    await visible('evaluation-one'); await layout('hypothesis')
    await click('Bevarade forskningskörningar'); await choose('analysis-research-run','research-one')
    await visible('RECOVERED_AFTER_RESTART'); await layout('retained-run')
    await choose('analysis-kind','prospective')
    for (let i=0;i<5;i++) {
      await choose('analysis-prediction',`shadow-${i}`)
      const summary = await page.$('article[aria-label="Vald prospektiv post"] details')
      if (!await summary.evaluate(e=>e.open)) await click('Prospektiv källevidens')
      await visible(`shadow-${i}`); await layout('prospective-'+i)
    }
    await click('Visa forskningsminne'); await choose('learning-session','session-one'); await choose('learning-attempt','1')
    await visible('-4.00 %'); await visible('Otillräckligt underlag'); await visible('<img src=x')
    assert.equal(await page.evaluate(()=>window.fixtureXss), undefined)
    await click('Plan och källidentiteter'); await visible('synthetic-long-'); await layout('learning-one')
    await choose('learning-attempt','2'); await visible('Inget användbart förslag')
    await visible('kausal användning eller förbättring är inte belagd'); await layout('learning-two')
    scenario='error'; await click('Uppdatera forskningsminne'); await visible('Visar senast hämtade forskningsminne'); await layout('stale')
    scenario='normal'; await click('Försök igen: forskningsminne'); await click('Tider och exakt indata'); await visible('input-two')
    await page.waitForFunction(()=>!document.body.innerText.includes('Visar senast hämtade forskningsminne'))
    scenario='error'; await page.reload({waitUntil:'networkidle0'}); await visible('Visar senast hämtade data'); await layout('reopen-cache')
    scenario='empty'; await page.reload({waitUntil:'networkidle0'})
    await visible('Inga konfigurerade instrument i underlaget.'); await choose('analysis-kind','historical'); await visible('Inga historiska strategiresultat finns.'); await click('Visa forskningsminne')
    await visible('Inga ändliga, historiska eller återkommande forskningssessioner'); await layout('empty')
    await page.close()
  }
  assert.deepEqual(failures, [])
  await writeFile('/results/result.json',JSON.stringify({status:'PASS',layer:'production-Web + fixture HTTP only',checks,requests},null,2))
} catch (error) {
  await writeFile('/results/result.json',JSON.stringify({status:'FAIL',layer:'production-Web + fixture HTTP only',checks,failures,error:String(error)},null,2))
  throw error
} finally {
  await browser?.close()
  server.close()
}
