import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { expect, it } from 'vitest';
import Contact from '../../src/pages/Contact';

it('a field is checked when you leave it, an empty one is left alone until you send', () => {
  render(<MemoryRouter><Contact /></MemoryRouter>);
  const email = screen.getByLabelText('Email'); expect(email.getAttribute('aria-required')).toBe('true');
  fireEvent.blur(email); expect(screen.queryByText(/name@example\.com/)).toBeNull();
  fireEvent.change(email, { target: { value: 'riya@' } }); fireEvent.blur(email); expect(screen.getByText(/name@example\.com/)).toBeTruthy(); expect(email.getAttribute('aria-invalid')).toBe('true');
  fireEvent.change(email, { target: { value: 'riya@mail.in' } }); fireEvent.blur(email); expect(screen.queryByText(/name@example\.com/)).toBeNull();
});
