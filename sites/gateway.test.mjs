import assert from 'node:assert/strict'
import { handle as POST } from './app/mcp/route.ts'
import { streamable } from './lib/upstream.ts'
const host = 'reader-edition.hf.space'
async function rpc(method, params = {}, signingKey) {
  return (
    await POST(
      new Request('https://localhost/mcp', {
        method: 'POST',
        body: JSON.stringify({ id: 1, jsonrpc: '2.0', method, params }),
      }),
      host, signingKey,
    )
  ).json()
}
const call = (name, args) => rpc('tools/call', { name, arguments: args })
assert.ok((await rpc('server/discover')).result.capabilities.tools)
assert.deepEqual((await rpc('tools/list')).result.tools.map(t => t.name), [
  'tf_search', 'tf_features', 'cal_lexicon_lookup', 'cal_token_analysis_api',
  'cal_kwic_api', 'cal_colloc_api', 'cal_line_analysis_api', 'cal_greek_text_api',
  'cal_compare_api', 'agora_tools', 'agora_call',
])
for (const [name, args] of [
  ['cal', {}],
  ['get_passage', { book: 'JOHN', chapter: '16', verse: 27 }],
  ['describe_features', { corpus: 'cal' }],
  ['list_corpora', { url: 'x' }],
  ['morphological_search', {}],
])
  assert.equal((await call(name, args)).error.code, -32602)
globalThis.fetch = async (url, o) => {
  const { id } = JSON.parse(o.body)
  if (id === 1)
    return Response.json(
      { id, result: { protocolVersion: '2025-11-25' } },
      { headers: { 'mcp-session-id': 'abc' } },
    )
  assert.equal(o.headers['Mcp-Session-Id'], 'abc')
  if (!id) return new Response(null, { status: 202 })
  return new Response('data: {"id":2,"result":{"content":[]}}\r\n\r\n', {
    headers: { 'content-type': 'text/event-stream' },
  })
}
assert.deepEqual(await streamable(host, 'test', {}, AbortSignal.timeout(1000)), { content: [] })
console.log('Gateway checks passed')
assert.equal((await call('tf_search', { corpus: 'unknown', template: 'word' })).error.code, -32602)
assert.equal((await call('agora_call', { service: 'https://example.org', tool: 'install' })).error.code, -32602)
assert.equal((await call('cal_lexicon_lookup', {})).error.code, -32602)
assert.equal((await call('cal_kwic_api', { lemma_key: 'br N' })).result.isError, true)
const { generateKeyPairSync, verify } = await import('node:crypto')
const { privateKey, publicKey } = generateKeyPairSync('ed25519')
const key = privateKey.export({ format: 'der', type: 'pkcs8' }).toString('base64')
const nonces = new Set()
let forwarded
let payload = { services: {cal:46} }
globalThis.fetch = async (url, o) => {
  assert.equal(url, 'https://reader-edition.hf.space/agora/cal/mcp/')
  const body = JSON.parse(o.body)
  if (body.method === 'tools/call') forwarded = body.params
  const token = o.headers.Authorization.slice(7)
  const [v, s, n, signature] = token.split('.')
  assert.equal(v, 'agora-v1')
  assert.ok(!nonces.has(n))
  nonces.add(n)
  assert.ok(
    verify(
      null,
      Buffer.from('reader-edition.hf.space/' + [v, s, n].join('.')),
      publicKey,
      Buffer.from(signature, 'base64'),
    ),
  )
  const { id } = JSON.parse(o.body)
  if (id === 1) return Response.json({ id, result: { protocolVersion: '2025-11-25' } })
  if (!id) return new Response(null, { status: 202 })
  return Response.json({
    id,
    result: { content: [], structuredContent: payload },
  })
}
const { handle } = await import('./app/mcp/route.ts')
const res = await handle(
  new Request('https://localhost/mcp', {
    method: 'POST',
    body: JSON.stringify({
      jsonrpc: '2.0',
      id: 10,
      method: 'tools/call',
      params: { name: 'agora_tools', arguments: {} },
    }),
  }),
  host,
  key,
)
const summary = (await res.json()).result.structuredContent
assert.equal(summary.services.cal, 46)
assert.equal(summary.space_host, host)
assert.equal(nonces.size, 3)
const signed = (name, args) => rpc('tools/call', {name,arguments:args},key)
assert.deepEqual((await signed('agora_tools',{service:'future-service'})).result.structuredContent.services,payload.services)
const comparison = { witness1: '540011', witness2: '51001', passages: '2201-2203' }
await signed('cal_compare_api', comparison)
assert.deepEqual(forwarded, {name: 'cal_compare_api', arguments: comparison})
assert.equal((await signed('cal_compare_api', {...comparison, check: true})).error.code, -32602)
for (const [name,args] of [
  ['cal_kwic_api',{lemma_key:'br N', dialect_id:'6'}],
  ['cal_colloc_api',{words:[['br N'],['mlk N']], dialect_id:'6'}],
]) {
  await signed(name, {...args, include_xrefs:false})
  assert.equal(forwarded.arguments.include_xrefs,false)
  assert.ok(!('include_variants' in forwarded.arguments))
  assert.equal((await signed(name,{...args,include_variants:true})).error.code,-32602)
}
payload = {service:'context', tool:'load_corpus'}
assert.deepEqual((await signed('agora_call',{service:'context',tool:'load_corpus',arguments:{resource_id:'gothic'}})).result.structuredContent,payload)
payload = {tools:['search-endpoints']}
assert.deepEqual((await signed('agora_tools',{service:'sefaria-developers'})).result.structuredContent,payload)
console.log('Signed requests and private tool validation passed')

let sent = 0
globalThis.fetch = async () => {
  sent++
  throw Error('unexpected network request')
}
for (const bad of [
  undefined,
  '',
  'not-a-space.com',
  'reader.hf.space@other.com',
  'reader.hf.space/a',
  'https://reader.hf.space',
]) {
  const req = new Request('https://localhost/mcp', {
    method: 'POST',
    body: JSON.stringify({
      jsonrpc: '2.0',
      id: 10,
      method: 'tools/call',
      params: { name: 'agora_tools', arguments: {} },
    }),
  })
  assert.ok((await (await handle(req, bad, key)).json()).result.isError)
}
assert.equal(sent, 0)
