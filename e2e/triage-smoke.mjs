// Focused regression of existing CreditMaxx behavior. No model calls or real payments.
import { spawn } from 'node:child_process'
import { existsSync } from 'node:fs'
import { mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import assert from 'node:assert/strict'
import { chromium } from 'playwright'

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..')
const OUT = path.join(ROOT, 'e2e', 'artifacts', 'triage-regression')
const API = 'http://127.0.0.1:8078'
const WEB = 'http://127.0.0.1:5178'
const tmp = await mkdtemp(path.join(os.tmpdir(), 'creditmaxx-regression-'))
const children = []
const report = { started_at: new Date().toISOString(), provider: 'none', checks: [], passed: false }
let browser

function start(command, args, cwd, env) {
  const child = spawn(command, args, { cwd, env: { ...process.env, ...env }, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe'] })
  child.output = ''
  child.stdout.on('data', d => { child.output += d })
  child.stderr.on('data', d => { child.output += d })
  child.on('error', error => { child.output += error.message })
  children.push(child)
}

async function until(fn, name) {
  const deadline = Date.now() + 30_000
  while (Date.now() < deadline) {
    const result = await fn()
    if (result) return result
    await new Promise(resolve => setTimeout(resolve, 200))
  }
  throw new Error(`Timed out: ${name}`)
}

async function api(route) {
  const res = await fetch(API + route)
  assert.equal(res.status, 200)
  return res.json()
}

try {
  await mkdir(OUT, { recursive: true })
  const python = ['bin/python', 'Scripts/python.exe'].map(p => path.join(ROOT, 'backend', '.venv', p)).find(existsSync)
  assert.ok(python, 'Install backend/.venv first')
  start(python, ['-m', 'uvicorn', 'main:app', '--host', '127.0.0.1', '--port', '8078'], path.join(ROOT, 'backend'), {
    DATABASE_URL: '', SQLITE_PATH: path.join(tmp, 'history.sqlite3'), SEED_DEMO_DATA: 'true',
    GEMINI_API_KEY: '', GEMINI_LIVE: '0', TRIAGE_ENABLED: 'false', TRIAGE_PROVIDER: 'none',
  })
  start(process.execPath, [path.join(ROOT, 'frontend/node_modules/vite/bin/vite.js'), '--host', '127.0.0.1', '--port', '5178', '--strictPort'],
    path.join(ROOT, 'frontend'), { VITE_PROXY_TARGET: API })
  const health = await until(async () => {
    if (children.some(child => child.exitCode !== null)) throw new Error(children.map(c => c.output).join('\n'))
    try { const res = await fetch(WEB + '/api/health'); return res.ok ? res.json() : null } catch { return null }
  }, 'fresh backend and frontend')
  assert.equal(health.db_mode, 'sqlite')
  assert.equal(health.gemini_configured, false)
  assert.equal((await fetch(API + '/api/triage/health')).status, 404)
  report.health = health
  browser = await chromium.launch({ channel: process.env.E2E_BROWSER_CHANNEL || 'chrome' })
  report.browser = browser.version()
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } })
  page.setDefaultTimeout(15_000)
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.goto(WEB + '/?geo=40.73342,-73.98788')
  await page.getByRole('button', { name: /^Amex Gold ending 4821, earns \$3\.06 here$/ }).waitFor()
  report.checks.push('Trader Joe recommendation shows Amex Gold and $3.06')

  const before = await api('/api/missed?days=30&limit=200')
  await page.getByRole('button', { name: 'Pay', exact: true }).click()
  await page.getByRole('button', { name: 'Hold to pay with Amex Gold' }).hover()
  await page.mouse.down()
  await page.waitForTimeout(1600)
  await page.mouse.up()
  await page.getByText('+$3.06 back').waitFor()
  const after = await until(async () => {
    const current = await api('/api/missed?days=30&limit=200')
    return current.transaction_count === before.transaction_count + 1 && current
  }, 'one saved purchase')
  const saved = after.recent.find(t => !before.recent.some(old => old.id === t.id))
  assert.equal(saved.card_used_id, 'amex-gold')
  assert.equal(saved.amount_cents, 4250)
  assert.equal(saved.earned_cents, 306)
  report.checks.push('Hold-to-pay saved exactly one simulated $42.50 purchase earning $3.06')
  await page.getByRole('button', { name: /^Hold to pay with/ }).waitFor({ state: 'hidden' })

  const nav = page.getByRole('navigation', { name: 'Main' })
  await nav.getByRole('button', { name: 'Scan' }).click()
  await page.getByRole('button', { name: 'Try a sample cart' }).click()
  await page.getByText('$17.55', { exact: true }).waitFor()
  await page.getByText('SAVE15').waitFor()
  await page.getByRole('button', { name: 'I used a different card' }).click()
  await page.getByRole('radio', { name: /Everyday Debit/ }).click()
  await page.getByRole('button', { name: 'Log with Everyday Debit' }).click()
  await page.getByText('Logged · $2.55 missed').waitFor()
  const logged = await until(async () => {
    const current = await api('/api/missed?days=30&limit=200')
    return current.transaction_count === after.transaction_count + 1 && current
  }, 'sample purchase saved')
  assert.equal(logged.total_missed_cents, after.total_missed_cents + 255)
  await page.getByRole('button', { name: 'See Rewards' }).click()
  await page.getByText(`$${(logged.total_missed_cents / 100).toFixed(2)}`, { exact: true }).waitFor()
  await page.getByText('Used Everyday Debit · best Apple Card').first().waitFor()
  report.checks.push('Sample Nike stack and saved rewards agree with API totals')
  await page.screenshot({ path: path.join(OUT, 'rewards.png') })
  assert.deepEqual(errors, [])
  report.passed = true
} catch (error) {
  report.error = error.message
  process.exitCode = 1
} finally {
  await browser?.close()
  await Promise.all(children.map(child => new Promise(resolve => {
    if (child.exitCode !== null) return resolve()
    child.once('exit', resolve)
    child.kill()
  })))
  // tmp is the unique mkdtemp directory created by this process, never user history.
  await rm(tmp, { recursive: true, force: true })
  report.finished_at = new Date().toISOString()
  await writeFile(path.join(OUT, 'report.json'), JSON.stringify(report, null, 2) + '\n')
  console.log(JSON.stringify(report, null, 2))
}
