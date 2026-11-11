/**
 * Formatação de valores. Dinheiro chega da API como texto exato ("1213.11"); nunca vira número de
 * ponto flutuante aqui, para não perder centavos.
 */

/** "393761.51" → "R$ 393.761,51"; "-4.8" → "−R$ 4,80". Aceita número inteiro também. */
export function brl(valor: string | number | null | undefined): string {
  if (valor === null || valor === undefined || valor === '') return '—'
  const texto = String(valor).trim()
  const negativo = texto.startsWith('-')
  const [inteiro = '0', fracao = ''] = texto.replace(/^[-+]/, '').split('.')
  if (!/^\d+$/.test(inteiro) || (fracao && !/^\d+$/.test(fracao))) return texto
  const centavos = (fracao + '00').slice(0, 2)
  if (fracao.length > 2 && /[1-9]/.test(fracao.slice(2))) {
    // Não deveria acontecer (a API manda centavos). Mostra tudo em vez de arredondar escondido.
    return `${negativo ? '−' : ''}R$ ${agrupar(inteiro)},${fracao}`
  }
  return `${negativo ? '−' : ''}R$ ${agrupar(inteiro.replace(/^0+(?=\d)/, ''))},${centavos}`
}

function agrupar(inteiro: string): string {
  return inteiro.replace(/\B(?=(\d{3})+(?!\d))/g, '.')
}

/** Percentual a partir de fração em texto: "0.02" → "2%"; "0.015" → "1,5%". */
export function percentual(fracao: string | number): string {
  const n = Number(fracao) * 100
  return `${n.toLocaleString('pt-BR', { maximumFractionDigits: 2 })}%`
}

/** ISO → "11/11/2026 15:21". */
export function dataHora(iso: string | null | undefined): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
}

export const ROTULO_STATUS: Record<string, string> = {
  aberta: 'Aberta',
  em_analise: 'Em análise',
  fechada: 'Fechada',
  nao_iniciado: 'Não iniciado',
  em_conferencia: 'Em conferência',
  conferido: 'Conferido',
  com_pendencia: 'Com pendência',
}
