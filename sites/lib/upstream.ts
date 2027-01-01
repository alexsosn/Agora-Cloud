function spaceOrigin(hostname: string) {
  if (!/^[a-z0-9][a-z0-9-]{0,62}\.hf\.space$/.test(hostname))
    throw Error('Invalid AGORA_SPACE_HOST')
  return 'https://' + hostname
}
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
      clientInfo: { name: 'Agora Cloud', version: '1.2.0' },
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
  hostname: string,
  key?: string,
) {
  if (!key) throw Error('Gateway credential unavailable')
  const result = await streamable(hostname, name, args, AbortSignal.timeout(55000), key)
  if (result.isError) return result
  if (!result.structuredContent) {
    const text = result.content?.[0]?.text
    try {
      result.structuredContent = JSON.parse(text)
    } catch {
      result.structuredContent = { text }
    }
  }
  const data = result.structuredContent
  if (name === 'agora_tools' && data?.services) {
    data.space_host = hostname
    result.content = [{ type: 'text', text: JSON.stringify(data) }]
  }
  if (name === 'list_corpora' && !data?.gothic) throw Error('Missing metadata')
  if (['get_passage','describe_features','similar_passages','search_lemma','lemma_frequency',
       'morphological_search','lemma_collocations'].includes(name) && data?.status !== 'pending' &&
      (data?.source?.corpus !== 'gothic' || !data.source.revision))
    throw Error('Missing provenance')
  return result
}
