// The parts of RAJI that ask our own model, by the name the server counts them with (rji_models.generate: the file's name without "rji_").
// test/rjiParts.test.ts reads the server's files, so a new part can't be missing from the list "Which model answers".
export const PART_NAMES: Record<string, string> = {
  chat: 'Chat', zero: 'RAJI 1.0 answers', support: 'Help answers', agent: 'Help desk', translate: 'Translation', content: 'Captions and posts', biz: 'Business help', assist: 'Writing help', tools: 'Document tools',
  extra: 'Catch me up and talking', leads: 'Leads', outreach: 'Messages to customers', auto: 'Automatic replies', editor: 'Editor', magic_edit: 'Spelling in pictures', make: 'Promotion forms', insights: 'Admin insights',
  raji_crew: 'Skills and crew', raji_trust: 'Help with the screen', raji_ads: 'Ad ideas', content_plan: '12 weeks of posts',
};
export const PARTS = Object.keys(PART_NAMES);
