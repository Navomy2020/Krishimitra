import { describe, it, expect } from 'vitest'
import { render, MessageError } from './renderer'

describe('render', () => {
  it('returns English text for a valid key', () => {
    expect(render('common.next', {}, 'en')).toBe('Next')
  })
  it('returns Malayalam when available', () => {
    expect(render('common.next', {}, 'ml')).toBe('അടുത്തത്')
  })
  it('falls back to English when Malayalam is empty', () => {
    expect(render('plan.header', { disease: 'blast' }, 'ml')).toBe('Treatment plan for blast')
  })
  it('replaces placeholders', () => {
    expect(render('ui.question.frame', { n: 2, total: 5 }, 'en')).toBe('Question 2 of 5')
  })
  it('throws on a missing parameter', () => {
    expect(() => render('ui.question.frame', { n: 2 }, 'en')).toThrow(MessageError)
  })
  it('throws on an unknown key', () => {
    expect(() => render('nope.nothing', {}, 'en')).toThrow(MessageError)
  })
})