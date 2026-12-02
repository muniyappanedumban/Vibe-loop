import { Link } from 'react-router-dom';
import { ShotStage } from './ui';

// A gently moving strip of real VibeLoop screens. Every screen is a clean capture from the app with no
// sample people or numbers. The moving copy is decorative; the first copy is the accessible list.
export type TourItem = { file: string; title: string; caption: string; to: string; tag?: string; icon?: string };

export const TOUR: TourItem[] = [
  { file: 'onboarding', title: 'Glow', caption: 'Share your world. Let it glow.', to: '/features/glow', tag: 'Public side', icon: 'glow' },
  { file: 'drift', title: 'Roam', caption: 'Discover people, #tags and Hoods.', to: '/features/glow', tag: 'Discover', icon: 'glow' },
  { file: 'create-studio', title: 'Vibeworks', caption: 'Drop, Thought or Blink — with Vibe Lenses.', to: '/features/vibe-studio', tag: 'Vibe Lenses', icon: 'studio' },
  { file: 'new-loop', title: 'Looplab', caption: 'Set up a test Loop for honest feedback.', to: '/features/loops', tag: 'Loop Score', icon: 'loops' },
  { file: 'new-mood', title: 'Moods', caption: 'A 24-hour status, for the people you choose.', to: '/features/moods', tag: '24 hours', icon: 'moods' },
  { file: 'hush-privacy', title: 'Hush privacy', caption: 'Whispers, last seen, ghost hours — your call.', to: '/features/hush', tag: 'Ghost hours', icon: 'hush' },
  { file: 'hidden-vault', title: 'Hideaway', caption: 'A PIN-locked space for private chats.', to: '/features/vault', tag: 'PIN-locked', icon: 'vault' },
  { file: 'new-hood', title: 'Hoods', caption: 'Start a community, open or secret.', to: '/features/hoods', tag: 'Community', icon: 'hoods' },
  { file: 'vibemoji', title: 'VibeMoji', caption: '1,000 original emoji to react with.', to: '/features/glow', tag: '1,000 emoji', icon: 'moods' },
  { file: 'wellbeing', title: 'Wellbeing', caption: 'Limits, breaks and bedtime.', to: '/features/wellbeing', tag: 'Your time', icon: 'wellbeing' },
  // R100 (owner, 2 Dec): the 'languages' tile (English, தமிழ், हिन्दी and more · 8 languages) is held back: English only until each language is native-reviewed.
  { file: 'outbox', title: 'Outbox', caption: 'Made offline? It sends itself later.', to: '/features/vibe-studio', tag: 'Works offline', icon: 'download' },
];

function Item({ it, hidden }: { it: TourItem; hidden?: boolean }) {
  return (
    <li className="tour__item" aria-hidden={hidden || undefined}>
      <Link to={it.to} tabIndex={hidden ? -1 : undefined} className="tour__link">
        <ShotStage it={hidden ? { ...it, caption: it.caption } : it} />
        <span className="tour__title">{it.title}</span>
        <span className="tour__cap">{it.caption}</span>
      </Link>
    </li>
  );
}

export function ScreenTour({ items = TOUR }: { items?: TourItem[] }) {
  return (
    <div className="tour">
      <ul className="tour__track">
        {items.map(it => <Item key={it.file} it={it} />)}
        {items.map(it => <Item key={it.file + '-2'} it={it} hidden />)}
      </ul>
    </div>
  );
}
