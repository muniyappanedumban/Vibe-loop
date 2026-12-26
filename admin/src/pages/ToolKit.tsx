/* Free tools for pictures, video, sound and 3D, on one card at the top of Effects: the same switches as on All switches, and the page with the settings of each. */
import { KIT } from '../App';
import { SwitchHere } from '../TurnOn';
import { TOOLS } from '../toolKit';

export function ToolKit() {
  const { Card } = KIT;
  return <Card title="Our free tools: pictures, video, sound and 3D"><p className="note">These are parts of LoopVib. No paid service, no key and no set-up by people. For one state, plan or person use <a className="link" href="#/switchdesk">Switch desk</a>.</p>
    <div className="grid g2">{TOOLS.map(t => <section key={t.name}><h3 className="small">{t.name}</h3><p className="muted small">{t.where}</p><SwitchHere k={t.keys} />
      <p className="small">{t.page === 'effects' ? t.settings : <a className="link" href={`#/${t.page}`}>{t.settings}</a>}</p></section>)}</div></Card>;
}
