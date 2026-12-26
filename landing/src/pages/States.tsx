// Next phase 57 statePages (features.statePages, OFF): /in lists every state; /in/:slug is that state's page. Off: both are "not found" (Hideable, server 404).
import { useEffect } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Crumbs, CtaBand } from '../components/ui';
import { NotFound } from './Legal';
import { STATES, stateBySlug } from '../content/states';

const useTitle = (t: string) => useEffect(() => { const was = document.title; document.title = t; return () => { document.title = was; }; }, [t]);

export function StatesIndex() {
  useTitle('LoopVib in every state of India');
  return (<>
    <Crumbs trail={[{ label: 'States' }]} />
    <section className="container page-hero"><div><h1>LoopVib in every state</h1>
      <p className="lead">LoopVib is made in Dharmapuri, Tamil Nadu, for people all over India. Pick your state to see how people there use Glow, Hush and local groups.</p></div></section>
    <section className="section"><div className="container"><ul className="grid">
      {STATES.map(s => <li key={s.code}><Link to={`/in/${s.slug}`}>{s.name}</Link></li>)}
    </ul></div></section>
  </>);
}

export function StatePage() {
  const s = stateBySlug(useParams().slug);
  useTitle(s ? `LoopVib in ${s.name}` : 'Not found');
  if (!s) return <NotFound />;
  const where = s.ut ? 'this union territory' : 'this state';
  return (<>
    <Crumbs trail={[{ label: 'States', to: '/in' }, { label: s.name }]} />
    <section className="container page-hero"><div><h1>LoopVib in {s.name}</h1>
      <p className="lead">Share your day in Glow, talk privately with family and friends in Hush, and find local groups from {s.name}.</p></div></section>
    <section className="section"><div className="container">
      <h2>Local groups near you</h2><p>Start or join a local group for your town, college, club or street in {where}. Topic rooms and a notice board keep it tidy.</p>
      <h2>Glow for {s.name}</h2><p>Post photos, short videos and thoughts, and find creators and small businesses from {s.name}.</p>
      <h2>Hush, just for your people</h2><p>Private chats and calls with the few who matter. Hush has no ads.</p>
      <p><Link to="/in">All states</Link></p>
    </div></section>
    <CtaBand title={`Join LoopVib in ${s.name}`} body="Get the app and find your people." primary={{ to: '/download', label: 'Get LoopVib', id: 'state_download' }} />
  </>);
}
