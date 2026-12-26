import { Component, type ReactNode } from 'react';
import { isGone, loadAgain } from './brokenPage';

/** One part that breaks never takes the whole panel away (staff saw an empty white page): the menu stays and the page says what to do. A page whose file is gone
 *  after a release loads the new version by itself. at: where the person is; going somewhere else always starts clean. */
export class PageGuard extends Component<{ at?: string; children: ReactNode }, { error: unknown; at?: string }> {
  state = { error: null as unknown, at: this.props.at };
  static getDerivedStateFromProps(p: { at?: string }, s: { at?: string }) { return p.at !== s.at ? { at: p.at, error: null } : null; }
  static getDerivedStateFromError(error: unknown) { return { error: error || new Error('unknown') }; }
  componentDidCatch(error: unknown) { if (isGone(error)) void loadAgain(); else reportError(error); }      // main.tsx tells the server, as for every other fault
  render() {
    const { error } = this.state; if (!error) return this.props.children;
    const gone = isGone(error);
    return <section className="card pageguard" role="alert"><header className="card-h"><h3>{gone ? 'This page did not load' : 'This page stopped'}</h3></header>
      <p className="note">{gone ? 'The panel was updated while you had it open, or the connection broke. Load it again to go on.' : 'Something on it went wrong. The other pages work, and everything you saved is safe.'}</p>
      <div className="row"><button className="btn sm prism" onClick={() => { if (gone) location.reload(); else this.setState({ error: null }); }}>{gone ? 'Load again' : 'Open the page again'}</button>{gone ? null : <a className="btn sm ghost" href="#/dashboard">Dashboard</a>}</div></section>;
  }
}
