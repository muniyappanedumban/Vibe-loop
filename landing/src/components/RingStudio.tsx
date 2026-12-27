/* 27 Dec (landingStudio, OFF; only in the new look): the Studio page's own sections for picture, video, voice and 3D person. Every line names the app's switch behind it: while
   that is off, the line says so. The words are staff's to change (say). People and places are drawn by us; nothing is uploaded or measured here. */
import { useState, type ReactNode } from 'react';
import { Icon } from './Icon';
import { say, type SiteLook } from '../lib/siteLook';
import { Picks, Scene } from './RingFeature';

const PLACES: Record<string, string> = { Hills: 'camp', Dusk: 'dusk', 'City lights': 'neon', Night: 'night', 'A room': 'room' };
const PEOPLE = ['Ayesha', 'Dev', 'Ishaan', 'Kabir', 'Nila', 'Riya', 'Tara', 'Zoya'];
const STYLES: Record<string, string> = { Pop: 'pop', Karaoke: 'karaoke', Typewriter: 'type', Bounce: 'bounce' };

function Picture() {
  const [at, setAt] = useState('Dusk');
  return <div className="rcard"><Scene slug="vibe-studio" back={PLACES[at]} /><Picks name="The place behind the person" all={Object.keys(PLACES)} on={[at]} pick={setAt} /></div>;
}
function Film() {
  const [how, setHow] = useState('Pop'); const line = ['The', 'bus', 'is', 'early.'];
  return <div className="rcard"><div className="rfilm"><Scene slug="loops" /><p key={how} className={`rfilm__say rfilm__say--${STYLES[how]}`}>{line.map((w, i) => <span key={w} style={{ animationDelay: `${i * 0.32}s` }}>{w} </span>)}</p></div>
    <Picks name="How the words move" all={Object.keys(STYLES)} on={[how]} pick={setHow} /></div>;
}
function Person() {
  const [who, setWho] = useState('Riya');
  return <div className="rcard"><Scene slug="vibe-studio" back="camp" who={who.toLowerCase()} /><Picks name="One of our 3D people" all={PEOPLE} on={[who]} pick={setWho} /></div>;
}

/** [address on the page, its name, the lines [switch in the app, words]] */
export const STUDIO: [id: string, name: string, lines: [sw: string, words: string][]][] = [
  ['picture', 'Picture', [['newBackground', 'A new background: a colour, another photo of yours or the colours of a festival.'], ['photoBlur', 'The person stays sharp, the rest gets soft.'], ['filmPoster', 'A film poster from your photo, with your own title.']]],
  ['video', 'Video', [['captionStyles', 'Captions that move with the voice.'], ['beatCuts', 'Clips joined on the beat.'], ['autoEditOneTap', 'A first edit in one tap: silent parts out, cuts on the beat.']]],
  ['voice', 'Voice', [['studioVoice', 'Your written words, read aloud in one of our own voices.'], ['studioVoice', 'A made voice always carries its label.']]],
  ['person', '3D person', [['avatarPeople', 'A ready 3D person as your Glow or Hush photo.'], ['myAvatar', 'Your own, made from your photo on your phone. The photo is not sent and not kept.'], ['avatarMove', 'People that walk, talk, work or dance.']]],
];
export function StudioParts({ look }: { look: SiteLook | null }) {
  const live = (k: string) => look?.live?.[k] === true;
  const words: Record<string, [string, string, ReactNode]> = {
    picture: [say(look, "features.studioPictureTitle", "Change the place, keep the person."), say(look, "features.studioPictureLead", "The person and the place are two layers. Choose another place and see."), <Picture key="art" />],
    video: [say(look, "features.studioVideoTitle", "Cut it on the bus."), say(look, "features.studioVideoLead", "Join clips, set the words, done. Choose how the words move."), <Film key="art" />],
    voice: [say(look, "features.studioVoiceTitle", "Type it. Hear it."), say(look, "features.studioVoiceLead", "For the days when you don't want to speak yourself."), <Scene key="art" slug="moods" />],
    person: [say(look, "features.studioPersonTitle", "You, in 3D."), say(look, "features.studioPersonLead", "Not a photo. Choose one of the people we drew."), <Person key="art" />],
  };
  return <><nav className="container rstudio__go" aria-label="Parts of the Studio">{STUDIO.map(([id, name]) => <a key={id} href={`#${id}`}>{name}</a>)}</nav>
    {STUDIO.map(([id, name, lines], i) => <section key={id} id={id} className="section rdemo" aria-labelledby={`${id}-title`}><div className="container"><div className={`rdemo__pair ${i % 2 ? '' : 'rdemo__pair--turn'}`}>
      <div><span className="eyebrow">{name}</span><h2 id={`${id}-title`}>{words[id][0]}</h2><p className="lead">{words[id][1]}</p>
        <ul className="checks rstudio__lines">{lines.map(([sw, text]) => <li key={text}><Icon name={live(sw) ? 'check' : 'info'} size={18} /><span>{text}{live(sw) ? null : <em> Not on for everyone yet.</em>}</span></li>)}</ul></div>
      <div>{words[id][2]}</div></div></div></section>)}</>;
}
