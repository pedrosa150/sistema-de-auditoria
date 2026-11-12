import { brl, percentual } from '../formato'

describe('brl', () => {
  it.each([
    ['393761.51', 'R$ 393.761,51'],
    ['4.8', 'R$ 4,80'],
    ['0', 'R$ 0,00'],
    ['1213.11', 'R$ 1.213,11'],
    ['1000000', 'R$ 1.000.000,00'],
    ['-130.00', '−R$ 130,00'],
    ['0.10000', 'R$ 0,10'],
  ])('%s → %s', (entrada, saida) => {
    expect(brl(entrada)).toBe(saida)
  })

  it('não perde centavos que um float perderia', () => {
    // 0.1 + 0.2 em float dá 0.30000000000000004; aqui o texto da API é usado direto
    expect(brl('9007199254740993.07')).toBe('R$ 9.007.199.254.740.993,07')
  })

  it('valor com mais de 2 casas aparece inteiro, sem arredondar escondido', () => {
    expect(brl('1213.115')).toBe('R$ 1.213,115')
  })

  it('vazio vira traço', () => {
    expect(brl(null)).toBe('—')
  })
})

describe('percentual', () => {
  it('fração para percentual', () => {
    expect(percentual('0.02')).toBe('2%')
    expect(percentual('0.015')).toBe('1,5%')
  })
})
