// Form filler rules (RajiLife, rajiFormFill OFF): match a form's question to a saved detail. Pure; test/formFill.test.ts.
export type Saved = Partial<Record<'name' | 'father' | 'dob' | 'phone' | 'email' | 'address' | 'pin' | 'city' | 'state', string>>;
const RULES: [keyof Saved, RegExp][] = [
  ['father', /father|husband|guardian|पिता|தந்தை/i], ['dob', /birth|dob|जन्म|பிறந்த/i], ['phone', /mobile|phone|contact no|फ़ोन|मोबाइल|கைபேசி/i],
  ['email', /e-?mail|ईमेल/i], ['pin', /pin ?code|postal|zip|पिन/i], ['city', /city|town|शहर|நகரம்/i], ['state', /state|राज्य|மாநிலம்/i],
  ['address', /address|पता|முகவரி/i], ['name', /name|नाम|பெயர்/i]];
/** One line per question; the first rule that matches wins (father before name, so "Father's name" is not the person's own name). */
export function fillFor(questions: string, saved: Saved): { label: string; value: string | null }[] {
  return questions.split(/\n|;/).map(q => q.trim()).filter(Boolean).slice(0, 40).map(label => {
    const hit = RULES.find(([, rx]) => rx.test(label)); const v = hit ? saved[hit[0]] : undefined; return { label, value: v && v.trim() ? v.trim() : null };
  });
}
