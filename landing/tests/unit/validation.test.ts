import { passwordProblem, validateContact, validateLogin, validateSignup, normaliseHandle } from '../../src/lib/validation';

describe('validation (mirrors backend rules)', () => {
  it('password rules match backend password_ok', () => {
    expect(passwordProblem('short1A')).toMatch(/8 characters/);
    expect(passwordProblem('alllowercase1')).toMatch(/upper- and lower-case/);
    expect(passwordProblem('NoDigitsHere')).toMatch(/number/);
    expect(passwordProblem('Good1Password')).toBeNull();
  });
  it('contact form requires name, valid email, topic and a real message', () => {
    expect(validateContact({ name: '', email: 'x', topic: 'nope', message: 'hi' })).toEqual({
      name: expect.any(String), email: expect.any(String), topic: expect.any(String), message: expect.any(String),
    });
    expect(validateContact({ name: 'Asha', email: 'asha@example.in', topic: 'support', message: 'I need help with Hush.' })).toEqual({});
  });
  it('signup validates handle format and age confirmation', () => {
    const base = { name: 'Asha', handle: '@asha.k', email: 'asha@example.in', password: 'Good1Password', agree: true };
    expect(validateSignup(base)).toEqual({});
    expect(validateSignup({ ...base, handle: '@a' }).handle).toBeTruthy();
    expect(validateSignup({ ...base, handle: '@bad handle!' }).handle).toBeTruthy();
    expect(validateSignup({ ...base, agree: false }).agree).toMatch(/13/);
    expect(normaliseHandle('@@Asha')).toBe('asha');
  });
  it('login accepts email or @ID', () => {
    expect(validateLogin({ identifier: '@asha', password: 'x' })).toEqual({});
    expect(validateLogin({ identifier: 'asha@example.in', password: 'x' })).toEqual({});
    expect(validateLogin({ identifier: 'asha', password: '' })).toEqual({ identifier: expect.any(String), password: expect.any(String) });
  });
});
