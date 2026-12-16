# 实验：Web Agent 重连后重新注册请求路由

给 Web Agent 的浏览器工具写恢复测试时，可以分别核对页面、自动化客户端和任务结果。这个实验模拟浏览器持续运行、控制客户端主动断开再重连的场景。重连成功后，实验会核对同一标签页的内存标记，再发送一次测试请求。最后在新客户端注册路由，确认请求重新得到预期响应。

这个练习补充第十二章鲁棒性指标中的故障恢复。它使用 Playwright 的 `BrowserContext.route()` 模拟一个决策接口，无须模型密钥，也不会提交表单或访问真实业务网站。测试域名以 `.invalid` 结尾，页面和两次成功的接口响应都由脚本构造。

## 本地运行

在临时目录准备 Node.js 和实验依赖。实测使用 Node.js 24 与 Playwright 1.65.2。

```bash
npm init -y
npm install playwright@1.65.2
npx playwright install chromium
```

把下面的脚本保存为 `reconnect.mjs`，运行 `node reconnect.mjs`。脚本启动一个单独的 Chromium 进程，使用临时浏览器资料目录和环回地址的调试端口，结束时清理本地浏览器和资料。

```js
import assert from 'node:assert/strict'
import { mkdtemp, readFile, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { setTimeout as wait } from 'node:timers/promises'
import { chromium } from 'playwright'

const url = 'https://web-agent-fixture.invalid/'
const decisionUrl = new URL('/decision', url).href
const marker = 'playwright-client-route-fixture'

function fromBrowser(browser) {
  const context = browser.contexts()[0]
  assert.ok(context, 'The browser must have a default context')
  return context
}

async function decision(page) {
  return page.evaluate(async () => {
    try {
      const response = await fetch('/decision', {
        cache: 'no-store',
        signal: AbortSignal.timeout(2500),
      })
      return (await response.json()).mode
    } catch {
      return 'unavailable'
    }
  })
}

async function routeProof(cdpEndpoint) {
  const attach = () => chromium.connectOverCDP(cdpEndpoint, { noDefaults: true, timeout: 12000 })
  const observer = await attach()
  let client
  let page
  try {
    const context = fromBrowser(observer)
    await context.route(url, route => route.fulfill({
      contentType: 'text/html',
      body: '<!doctype html><title>Synthetic agent fixture</title><p id="marker">Ready</p>',
    }), { times: 1 })
    page = await context.newPage()
    await page.goto(url, { waitUntil: 'domcontentloaded' })
    await page.evaluate(value => { window.labMarker = value }, marker)

    client = await attach()
    await fromBrowser(client).route(decisionUrl, route => route.fulfill({ json: { mode: 'first-client' } }))
    const before = await decision(page)
    assert.equal(before, 'first-client')
    await client.close()

    client = await attach()
    const reattached = fromBrowser(client)
    const same = reattached.pages().find(candidate => candidate.url() === url)
    assert.ok(same, 'Existing tab must be visible after reconnect')
    assert.equal(await same.evaluate(() => window.labMarker), marker)
    const beforeRestore = await decision(same)
    assert.equal(beforeRestore, 'unavailable')

    await reattached.route(decisionUrl, route => route.fulfill({ json: { mode: 'second-client' } }))
    const afterRestore = await decision(same)
    assert.equal(afterRestore, 'second-client')
    return { runtime: observer.version(), originalTabStateRetained: true, before, beforeRestore, afterRestore }
  } finally {
    await client?.close()
    await page?.close()
    await observer.close()
  }
}

async function localProof() {
  const dir = await mkdtemp(join(tmpdir(), 'local-route-proof-'))
  const server = await chromium.launchPersistentContext(dir, {
    args: [
      '--remote-debugging-port=0',
      '--host-resolver-rules=MAP web-agent-fixture.invalid ~NOTFOUND',
    ],
  })
  try {
    for (let i = 0; i < 40; i++) {
      const file = await readFile(join(dir, 'DevToolsActivePort'), 'utf8').catch(() => '')
      const [port, path] = file.trim().split('\n')
      if (port && path) return await routeProof('ws://127.0.0.1:' + port + path)
      await wait(100)
    }
    throw new Error('Local DevTools endpoint unavailable')
  } finally {
    await server.close()
    await rm(dir, { recursive: true })
  }
}

try {
  const cdp = process.env.WEB_AGENT_CDP_ENDPOINT
  console.log(JSON.stringify(await (cdp ? routeProof(cdp) : localProof())))
} catch (error) {
  console.error(error.name, error.message.replaceAll(/(?:ws|wss):\/\/\S+/g, '[REDACTED]').slice(0, 480))
  process.exitCode = 1
}
```

## 核对结果

| 时点 | 要核对的事实 | 本次结果 |
| --- | --- | --- |
| 第一次连接并注册路由 | 合成请求收到第一个客户端构造的响应 | `first-client` |
| 重连完成，且暂未注册路由 | 原页面和内存标记仍在，合成接口暂时不可用 | `unavailable` |
| 在新客户端重新注册路由 | 合成请求收到第二个客户端构造的响应 | `second-client` |

`unavailable` 汇总了本实验里的请求失败、超时或无法解析响应。真正在业务恢复流程中，应分别记录这些失败原因。实验故意保留一个独立观察连接，用它维持测试页面。两次受测自动化连接则先后建立，单独负责注册各自的路由。

在 Web Agent 中，可以把相同的检查放在恢复路径上。重连后用预期 URL 和页面内可识别的状态找回目标标签页，并重新注册路由与事件监听。接着用无副作用的请求核对配置是否生效。如果任务在提交操作附近中断，先查询业务端的结果，再决定是否继续或重试。浏览器进程重启后的资料恢复可另设测试。

## 可选：使用专用的托管 Chromium

这份脚本也接受一个已运行的测试浏览器的浏览器级 CDP 地址。把该地址通过环境变量 `WEB_AGENT_CDP_ENDPOINT` 注入进程，再运行同一个脚本。两轮实测分别使用本地 Chromium 和开启全部出站阻断的专用 Cloudbrowser 测试浏览器，三项断言都通过。使用 Cloudbrowser 时可按其[连接文档](https://cloudbrowser.tv/docs/connections)创建用于测试的 CDP 授权，并在完成后收回授权、停止或删除独立测试实例。运行脚本会关闭创建的测试标签页并释放客户端连接，云浏览器的生命周期仍由创建方管理。

相关 API 可见 [Playwright 的 CDP 附着说明](https://playwright.dev/docs/api/class-browsertype#browser-type-connect-over-cdp)和[请求路由说明](https://playwright.dev/docs/api/class-browsercontext#browser-context-route)。
