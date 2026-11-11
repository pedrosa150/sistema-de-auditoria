/** Acesso à API. Mesmo endereço (o Vite encaminha /api em desenvolvimento), cookie de sessão. */

export class ErroApi extends Error {
  status: number
  constructor(status: number, mensagem: string) {
    super(mensagem)
    this.status = status
  }
}

async function pedir<T>(metodo: string, caminho: string, corpo?: unknown): Promise<T> {
  const resposta = await fetch(caminho, {
    method: metodo,
    credentials: 'same-origin',
    headers: {
      Accept: 'application/json',
      ...(corpo !== undefined ? { 'Content-Type': 'application/json' } : {}),
      // Proteção contra CSRF: a API recusa escrita sem este cabeçalho.
      ...(metodo !== 'GET' ? { 'X-Fiscalizacao': '1' } : {}),
    },
    body: corpo !== undefined ? JSON.stringify(corpo) : undefined,
  })
  if (!resposta.ok) {
    let mensagem = `Erro ${resposta.status}`
    try {
      const dados = await resposta.json()
      if (typeof dados?.detail === 'string') mensagem = dados.detail
    } catch {
      /* resposta sem JSON */
    }
    throw new ErroApi(resposta.status, mensagem)
  }
  return (await resposta.json()) as T
}

export const api = {
  get: <T>(caminho: string) => pedir<T>('GET', caminho),
  post: <T>(caminho: string, corpo?: unknown) => pedir<T>('POST', caminho, corpo ?? {}),
  patch: <T>(caminho: string, corpo: unknown) => pedir<T>('PATCH', caminho, corpo),
}

// ---------------------------------------------------------------- tipos da API

export type Papel = 'admin' | 'auditor'

export interface Usuario {
  email: string
  nome: string | null
  papel: Papel
  rotulo_papel: string
  ativo: boolean
  ultimo_acesso: string | null
  protegido: boolean
}

export interface Sessao {
  modo_local: boolean
  google: boolean
  usuario: Usuario | null
  permissoes: Record<string, boolean>
}

export interface Contrato {
  id: number
  numero: string
  hospital: string
  especialidade: string
}

export interface CompetenciaResumo {
  id: number
  rotulo: string
  status: 'aberta' | 'em_analise' | 'fechada'
  pacientes: number
  conferidos: number
  cobrado: string
  glosa_decidida: string
  validada_em: string | null
  arquivo: string | null
}

export interface Indicador {
  id: number
  nome: string
  meta: string
  resultado: string
  unidade: string
  conforme: boolean
  desconto: string
  memoria: string
}

export interface PacienteFechamento {
  id: number
  ordem: number | null
  nome: string
  pacote: string
  status: string
  cobrado: string
  glosa: string
  aprovado: string
  pendentes: number
  itens: string
  observacao: string
}

export interface Fechamento {
  competencia: { id: number; rotulo: string; status: string; validada_em: string | null; reclamacoes_ouvidoria: number }
  totais: {
    pacientes: number
    cobrado: string
    glosado: string
    glosa_pendente: string
    aprovado: string
    pendentes: number
    bloqueios: number
    orfas: number
  }
  imr: { percentual: string; desconto: string; a_pagar: string; indicadores: Indicador[] }
  pacientes: PacienteFechamento[]
  pendencias: string[]
  eventos: { tipo: string; em: string; por: string; justificativa: string | null }[]
}

export interface ItemRegistro {
  em: string
  por: string
  acao: string
  detalhe: string | null
  competencia_id: number | null
}
