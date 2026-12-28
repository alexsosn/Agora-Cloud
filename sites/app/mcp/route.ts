import { catalog } from '../../lib/tools.ts'
import { query } from '../../lib/upstream.ts'
const versions = ['2026-07-28', '2025-11-25', '2025-06-18', '2025-03-26']
export async function POST(req: Request) {
  const { env } = await import('cloudflare:workers')
  const config = env as { AGORA_SIGNING_KEY?: string; AGORA_SPACE_HOST?: string }
  return handle(req, config.AGORA_SPACE_HOST, config.AGORA_SIGNING_KEY)
}
export async function handle(req: Request, hostname?: string, key?: string) {
  const origin = req.headers.get('origin')
  if (origin && origin !== new URL(req.url).origin) return new Response(null, { status: 403 })
  let id: string | number | null = null
  const reply = (result: unknown) => Response.json({ jsonrpc: '2.0', id, result })
  const err = (code: number, message: string) =>
    Response.json({ jsonrpc: '2.0', id, error: { code, message } })
  let m: any
  try {
    m = await req.json()
  } catch {
    return err(-32700, 'Parse error')
  }
  if (m?.jsonrpc !== '2.0' || typeof m.method !== 'string') return err(-32600, 'Invalid request')
  if (m.id === undefined) return new Response(null, { status: 202 })
  id = m.id
  const p = m.params || {},
    capabilities = { tools: {} },
    serverInfo = { name: 'Agora Cloud', version: '1.0.0' }
  switch (m.method) {
    case 'server/discover':
      return reply({ supportedVersions: versions, capabilities, serverInfo })
    case 'initialize':
      return reply({
        protocolVersion: versions.includes(p.protocolVersion) ? p.protocolVersion : versions[1],
        capabilities,
        serverInfo,
      })
    case 'ping':
      return reply({})
    case 'tools/list':
      return reply({ tools: catalog.map((c) => c.tool) })
    case 'tools/call':
      break
    default:
      return err(-32601, 'Method not found')
  }
  const c = catalog.find((c) => c.tool.name === p.name)
  if (!c) return err(-32602, 'Unknown tool')
  const parsed = c.schema.safeParse(p.arguments ?? {})
  if (!parsed.success) return err(-32602, 'Check required fields, types and bounds.')
  const a = parsed.data as Record<string, unknown>
  if (p.name === 'cal_lexicon_lookup' && !a.lemma_key && !a.query)
    return err(-32602, 'Provide query or lemma_key.')
  if (
    p.name === 'morphological_search' &&
    (!(a.word || a.lemma || a.upos || a.feature) || !!a.feature !== !!a.value)
  )
    return err(-32602, 'Supply a filter and pair feature with value.')
  try {
    if (!hostname) throw Error('Missing AGORA_SPACE_HOST')
    const data = await query(c.tool.name, a, Object.keys(c.schema.shape), hostname, key)
    if (data.content && Array.isArray(data.content)) return reply(data)
    return reply({
      content: [{ type: 'text', text: JSON.stringify(data) }],
      structuredContent: data,
    })
  } catch (e) {
    const status = String(e).match(/HTTP \d{3}/)?.[0]
    return reply({
      isError: true,
      content: [
        {
          type: 'text',
          text:
            'Agora Cloud could not complete this query' +
            (status ? ' (' + status + ')' : '') +
            '. Check the Space status and retry.',
        },
      ],
    })
  }
}
export function GET() {
  return new Response(null, { status: 405, headers: { Allow: 'POST' } })
}
