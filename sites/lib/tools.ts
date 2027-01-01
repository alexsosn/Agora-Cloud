import { z } from 'zod/v4'
const corpus = z.literal('gothic').default('gothic'),
  lemma = z.string().min(1).max(256),
  optional = z.string().max(256).default(''),
  index = z.number().int().positive().max(9999),
  limit = z.number().int().min(1).max(100).default(30),
  offset = z.number().int().min(0).max(10000000).default(0)
const service = z.enum(['cal', 'sedra', 'simtho', 'perseus', 'ontotf', 'context', 'sefaria', 'sefaria-developers'])
const tfCorpus = z.enum([
  'cuc',
  'bhsa',
  'peshitta',
  'gothic',
  'dss',
  'sp',
  'targum',
  'extrabiblical',
  'syriac',
])
const term = z.string().min(1).max(400)
const scope = {
  dialect_id: term.nullable().optional(),
  text_ids: z.array(term).nullable().optional(),
  count_only: z.boolean().default(false),
  include_variants: z.boolean().default(true),
  page: z.number().int().positive().default(1),
}
const extra = [
  [
    'tf_search',
    'Text-Fabric search',
    'Execute a native Text-Fabric search template. Inspect tf_features first. For CUC try word g_cons=bʿl. A page is not a total count. For totals use context search via agora_call. If pending, repeat the same call after 10 seconds.',
    {
      corpus: tfCorpus,
      template: z.string().min(1).max(4000),
      features: z.array(term).max(15).optional(),
      limit: z.number().int().min(1).max(50).default(10),
      offset: z.number().int().min(0).max(5000).default(0),
    },
  ],
  [
    'tf_features',
    'Text-Fabric corpora',
    'Omit corpus for all native TF datasets and source revisions. Select a corpus for feature names, sections and node types. Repeat pending calls.',
    { corpus: tfCorpus.optional() },
  ],
  [
    'cal_lexicon_lookup',
    'CAL lexicon',
    'Look up a CAL root, headword or full form by query or exact lemma_key. Check matches_complete before interpreting homographs.',
    { query: term.nullable().optional(), lemma_key: term.nullable().optional() },
  ],
  [
    'cal_token_analysis_api',
    'CAL token analysis',
    'Get structured CAL token analysis by coordinate and zero-based word index.',
    { coordinate: term, word_index: z.number().int().min(0) },
  ],
  [
    'cal_kwic_api',
    'CAL concordance',
    'Find one CAL lemma in context by dialect or text IDs. Use CAL keys, e.g. br N. Dialect 6 is Syriac, 44 is Qumran. Use count_only to count.',
    { lemma_key: term, ...scope },
  ],
  [
    'cal_colloc_api',
    'CAL collocations',
    'Find two or three groups of CAL lemma keys near each other in texts or a dialect. Each inner list holds alternatives. Do not retry failed CAL API requests without asking.',
    {
      words: z.array(z.array(term).min(1).max(8)).min(2).max(3),
      within: z.number().int().min(1).max(50).default(5),
      any_order: z.boolean().default(true),
      ...scope,
    },
  ],
  [
    'agora_tools',
    'Agora directory',
    'Discover available services. Supply service to list its tools and add tool for its original input schema. Use context for Context-Fabric, cal for the full CAL catalog.',
    { service: service.optional(), tool: term.optional() },
  ],
  [
    'agora_call',
    'Agora tool call',
    'Run a read-only tool discovered via agora_tools. Pass native arguments as a JSON object. For context call load_corpus with resource_id before search. For BHSA prefer tf_search. TLHdig-TF via context is experimental. Repeat identical pending requests after 10 seconds.',
    { service, tool: term, arguments: z.record(z.string(), z.unknown()).default({}) },
  ],
] as const
export const registry = [
  ...extra,
  [
    'get_passage',
    'Passage lookup',
    'Gothic only. Retrieve tokens and lemmas at a canonical reference.',
    { book: z.string().regex(/^[A-Za-z0-9_]{1,24}$/), chapter: index, verse: index, corpus },
  ],
  [
    'similar_passages',
    'Similar passages',
    'Find parallel Gothic verses. Hybrid combines lemma TF-IDF (65%) and latent semantic analysis (35%). Lexical runs without GPU. Scores are not probabilities.',
    {
      book: z.string().regex(/^[A-Za-z0-9_]{1,24}$/),
      chapter: index,
      verse: index,
      corpus,
      limit: z.number().int().min(1).max(25).default(10),
      mode: z.enum(['hybrid', 'lexical', 'latent']).default('hybrid'),
    },
  ],
  [
    'search_lemma',
    'Lemma search',
    'Gothic exact lemma concordance with references and pagination.',
    { lemma, corpus, limit, offset },
  ],
  [
    'lemma_frequency',
    'Lemma frequency',
    'Count Gothic lemma occurrences by book with token denominators.',
    { lemma, corpus },
  ],
  [
    'morphological_search',
    'Morphological search',
    'Search Gothic tokens by exact lemma, form, POS and optional TF feature.',
    {
      lemma: optional,
      word: optional,
      upos: optional,
      feature: optional,
      value: optional,
      corpus,
      limit,
      offset,
    },
  ],
  [
    'lemma_collocations',
    'Collocations',
    'Count neighboring Gothic lemmas in a bounded window within each verse.',
    { lemma, corpus, window: z.number().int().min(1).max(10).default(3), limit },
  ],
  [
    'describe_features',
    'Corpus features',
    'Inspect Gothic features and node types. For other corpora call tf_features.',
    { corpus },
  ],
  [
    'list_corpora',
    'Corpus list',
    'List native Text-Fabric corpora, source revisions and licenses. Search with tf_search.',
    {},
  ],
] as const
export const catalog = registry.map(([name, title, description, fields]) => {
  const schema = z.object(fields).strict()
  const inputSchema = z.toJSONSchema(schema, { io: 'input', target: 'draft-7' }) as any
  delete inputSchema.$schema
  if (name === 'morphological_search')
    Object.assign(inputSchema, {
      anyOf: ['lemma', 'word', 'upos', 'feature'].map((k) => ({
        required: [k],
        properties: { [k]: { minLength: 1 } },
      })),
    })
  return {
    schema,
    tool: {
      name,
      title,
      description,
      inputSchema,
      annotations: {
        readOnlyHint: true,
        destructiveHint: false,
        idempotentHint: true,
        openWorldHint: true,
      },
    },
  }
})
