function spaceOrigin(hostname: string) {
  if (!/^[a-z0-9][a-z0-9-]{0,62}\.hf\.space$/.test(hostname))
    throw Error('Invalid AGORA_SPACE_HOST')
  return 'https://' + hostname
}
const native = new Set([
  'tf_search',
  'tf_features',
  'agora_tools',
  'agora_call',
  'cal_lexicon_lookup',
  'cal_token_analysis_api',
  'cal_kwic_api',
  'cal_colloc_api',
])
async function authorization(key: string, hostname: string) {
  const prefix = 'agora-v1.' + Math.floor(Date.now() / 1000) + '.' + crypto.randomUUID()
  const privateKey = await crypto.subtle.importKey(
    'pkcs8',
    Uint8Array.from(atob(key), (c) => c.charCodeAt(0)),
    { name: 'Ed25519' },
    false,
    ['sign'],
  )
  const sig = await crypto.subtle.sign(
    'Ed25519',
    privateKey,
    new TextEncoder().encode(hostname + '/' + prefix),
  )
  return 'Bearer ' + prefix + '.' + btoa(String.fromCharCode(...new Uint8Array(sig)))
}
async function send(
  url: string,
  signal: AbortSignal,
  body?: unknown,
  headers: Record<string, string> = {},
) {
  const r = await fetch(url, {
    signal,
    redirect: 'error',
    headers: {
      Accept: 'application/json, text/event-stream',
      'Content-Type': 'application/json',
      ...headers,
    },
    ...(body ? { method: 'POST', body: JSON.stringify(body) } : {}),
  })
  if (!r.ok) throw Error('Upstream HTTP ' + r.status)
  return r
}
async function event(r: Response, id?: number) {
  const reader = r.body!.pipeThrough(new TextDecoderStream()).getReader()
  let buf = ''
  try {
    while (true) {
      const { done, value } = await reader.read()
      buf += (value || '') + (done ? '\n\n' : '')
      const frames = buf.split(/\r?\n\r?\n/)
      buf = frames.pop()!
      for (const f of frames) {
        const data = f
          .split(/\r?\n/)
          .filter((x) => x.startsWith('data:'))
          .map((x) => x.slice(5))
          .join('\n')
        if (id === undefined) {
          if (/^event: *error/m.test(f)) throw Error('Upstream query failed')
          if (/^event: *complete/m.test(f)) return JSON.parse(data)[0]
        } else if (data.trim()) {
          const msg = JSON.parse(data)
          if (msg.id === id) return msg
        }
      }
      if (done) throw Error('Incomplete upstream response')
    }
  } finally {
    void reader.cancel().catch(() => {})
  }
}
export async function streamable(
  hostname: string,
  remote: string,
  args: unknown,
  signal: AbortSignal,
  key?: string,
) {
  const url = spaceOrigin(hostname) + '/agora/cal/mcp/'
  const headers: Record<string, string> = {}
  async function rpc(method: string, params: unknown, id?: number) {
    if (key) headers.Authorization = await authorization(key, hostname)
    const r = await send(url, signal, { jsonrpc: '2.0', id, method, params }, headers)
    if (id === undefined) {
      void r.body?.cancel()
      return
    }
    const session = r.headers.get('mcp-session-id')
    if (session) headers['Mcp-Session-Id'] = session
    const m = r.headers.get('content-type')?.includes('text/event-stream')
      ? await event(r, id)
      : ((await r.json()) as any)
    if (m.id !== id || m.error || !m.result) throw Error('Upstream MCP error')
    return m.result
  }
  const init = await rpc(
    'initialize',
    {
      protocolVersion: '2025-11-25',
      capabilities: {},
      clientInfo: { name: 'Agora Cloud', version: '1.0' },
    },
    1,
  )
  if (!['2025-11-25', '2025-06-18', '2025-03-26'].includes(init.protocolVersion))
    throw Error('Unsupported protocol')
  headers['MCP-Protocol-Version'] = init.protocolVersion
  await rpc('notifications/initialized', {})
  return rpc('tools/call', { name: remote, arguments: args }, 2)
}
export async function query(
  name: string,
  args: Record<string, unknown>,
  order: string[],
  hostname: string,
  key?: string,
) {
  const host = spaceOrigin(hostname)
  const signal = AbortSignal.timeout(55000)
  if (native.has(name)) {
    if (!key && name !== 'cal_lexicon_lookup') throw Error('Gateway credential unavailable')
    const result = await streamable(hostname, name, args, signal, key)
    if (!result.structuredContent && !result.isError) {
      const text = result.content?.[0]?.text
      try {
        result.structuredContent = JSON.parse(text)
      } catch {
        result.structuredContent = { text }
      }
    }
    if (name === 'agora_tools' && result.structuredContent?.services && !result.isError) {
      result.structuredContent.space_host = hostname
      result.content = [{ type: 'text', text: JSON.stringify(result.structuredContent) }]
    }
    return result
  }
  const url = host + '/gradio_api/call/' + name
  const { event_id } = (await (
    await send(url, signal, { data: order.map((k) => args[k]) })
  ).json()) as any
  if (!/^[a-f0-9-]{16,64}$/i.test(event_id)) throw Error('Invalid event')
  const raw = await event(await send(url + '/' + event_id, signal))
  const result = typeof raw === 'string' ? JSON.parse(raw) : raw
  if (name === 'list_corpora') {
    if (!result.gothic) throw Error('Missing metadata')
    if (!key) return { gothic: result.gothic }
    const meta = await streamable(hostname, 'tf_features', {}, signal, key)
    const entries = meta.structuredContent?.corpora
    if (!Array.isArray(entries)) throw Error('Missing private TF registry')
    const datasets = Object.fromEntries(entries.map((c: any) => [c.corpus, c]))
    return { ...datasets, gothic: { ...result.gothic, ...datasets.gothic } }
  }
  if (result?.source?.corpus !== 'gothic' || !result.source.revision)
    throw Error('Missing provenance')
  return result
}
