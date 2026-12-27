import type React from 'react';
import { WebPromo } from './components/WebPromo';
import { Route, Routes, useLocation } from 'react-router-dom';
import { pathHidden, useSiteLook } from './lib/siteLook';
import { Layout } from './components/Layout';
import Home from './pages/Home';
import { later, preloadLater } from './lib/later';
import { Suspense } from 'react';

// Every page but the home page is fetched when it is first opened (one small file each), so the first load carries only what the
// opened page needs. The prerendered HTML already holds the page's words, so a visitor sees them while the file is on its way.
// The 404 page (NotFound) stays with Legal: it is shown for a hidden or unknown address.
const Features = () => import('./pages/Features'), Audience = () => import('./pages/Audience'), Company = () => import('./pages/Company');
const LegalM = () => import('./pages/Legal'), AuthM = () => import('./pages/Auth'), PlayM = () => import('./pages/PlayPages'), StatesM = () => import('./pages/States');
const ProductsM = () => import('./pages/Products'), MoreM = () => import('./pages/More');
const FeatureDetail = later(Features, m => m.FeatureDetail), FeaturesIndex = later(Features, m => m.FeaturesIndex);
const Advertisers = later(Audience, m => m.Advertisers), Business = later(Audience, m => m.Business), Creators = later(Audience, m => m.Creators);
const About = later(Company, m => m.About), Help = later(Company, m => m.Help), Safety = later(Company, m => m.Safety);
const Contact = later(() => import('./pages/Contact'), m => m.default);
const Enterprise = later(() => import('./pages/Enterprise'), m => m.Enterprise);
const StatePage = later(StatesM, m => m.StatePage), StatesIndex = later(StatesM, m => m.StatesIndex);
const Find = later(() => import('./pages/Find'), m => m.Find);
const Cookies = later(LegalM, m => m.Cookies), Delivery = later(LegalM, m => m.Delivery), Grievance = later(LegalM, m => m.Grievance), HouseRules = later(LegalM, m => m.HouseRules);
const NotFound = later(LegalM, m => m.NotFound), Privacy = later(LegalM, m => m.Privacy), Refunds = later(LegalM, m => m.Refunds), Terms = later(LegalM, m => m.Terms);
const Login = later(AuthM, m => m.Login), SpaceLogin = later(AuthM, m => m.SpaceLogin), Signup = later(AuthM, m => m.Signup);
const ChildSafety = later(PlayM, m => m.ChildSafety), DeleteAccount = later(PlayM, m => m.DeleteAccount), Licences = later(PlayM, m => m.Licences);
const Download = later(() => import('./pages/Download'), m => m.Download);
const ProductDetail = later(ProductsM, m => m.ProductDetail), ProductsIndex = later(ProductsM, m => m.ProductsIndex);
const Accessibility = later(MoreM, m => m.Accessibility), Compare = later(MoreM, m => m.Compare), Partners = later(MoreM, m => m.Partners), Press = later(MoreM, m => m.Press), Status = later(MoreM, m => m.Status), Stories = later(MoreM, m => m.Stories);

/** Tests and the prerender call this once so that every page renders at once, as in the browser after its file arrived. */
export const preloadPages = preloadLater;

/** While a page's file is on its way: a calm, empty page of the usual height (the prerendered words stay on screen when the address was typed). */
const Wait = () => <main className="page-wait" aria-busy="true" aria-label="Loading" />;
const S = ({ children }: { children: React.ReactElement }) => <Suspense fallback={<Wait />}>{children}</Suspense>;

/** R160: a page staff hid in admin Websites answers as not found; while the answer is on its way it shows as built. */
function Hideable({ children }: { page: string; children: React.ReactElement }) { return pathHidden(useSiteLook(), useLocation().pathname) ? <NotFound /> : children; }

/** LoopVib for Enterprise: the page exists only while the admin has both switches on (enterprise, entRequestForm). Off, the website's server answers "not found"
 *  before this runs; built like every page, so a shared link shows its own name and words. */
function EnterpriseGate() { const look = useSiteLook(); return look?.live && look.enterprise !== true ? <NotFound /> : <Enterprise />; }

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Home />} />
        <Route path="features" element={<S><Hideable page="features"><><FeaturesIndex /><WebPromo page="features" /></></Hideable></S>} />
        <Route path="features/:slug" element={<S><Hideable page="features"><FeatureDetail /></Hideable></S>} />
        <Route path="products" element={<S><Hideable page="products"><><ProductsIndex /><WebPromo page="products" /></></Hideable></S>} />
        <Route path="products/:slug" element={<S><Hideable page="products"><ProductDetail /></Hideable></S>} />
        <Route path="creators" element={<S><Hideable page="creators"><><Creators /><WebPromo page="creators" /></></Hideable></S>} />
        <Route path="business" element={<S><Hideable page="business"><><Business /><WebPromo page="business" /></></Hideable></S>} />
        <Route path="enterprise" element={<S><EnterpriseGate /></S>} />
        <Route path="advertisers" element={<S><Hideable page="advertisers"><><Advertisers /><WebPromo page="advertisers" /></></Hideable></S>} />
        <Route path="safety" element={<S><Safety /></S>} />
        <Route path="delete-account" element={<S><DeleteAccount /></S>} />
        <Route path="child-safety" element={<S><ChildSafety /></S>} />
        <Route path="licences" element={<S><Licences /></S>} />
        <Route path="download" element={<S><Download /></S>} />
        <Route path="about" element={<S><Hideable page="about"><><About /><WebPromo page="about" /></></Hideable></S>} />
        <Route path="help" element={<S><Help /></S>} />
        <Route path="find" element={<S><Find /></S>} />
        <Route path="contact" element={<S><Hideable page="contact"><Contact /></Hideable></S>} />
        <Route path="compare" element={<S><Compare /></S>} />
        <Route path="press" element={<S><Press /></S>} />
        <Route path="status" element={<S><Status /></S>} />
        <Route path="accessibility" element={<S><Accessibility /></S>} />
        <Route path="partners" element={<S><Partners /></S>} />
        <Route path="stories" element={<S><Stories /></S>} />
        <Route path="privacy" element={<S><Privacy /></S>} />
        <Route path="terms" element={<S><Terms /></S>} />
        <Route path="house-rules" element={<S><HouseRules /></S>} />
        <Route path="grievance" element={<S><Grievance /></S>} />
        <Route path="cookies" element={<S><Cookies /></S>} />
        <Route path="refund" element={<S><Refunds /></S>} />
        <Route path="shipping" element={<S><Delivery /></S>} />
        <Route path="login" element={<S><Hideable page="login"><Login /></Hideable></S>} />
        <Route path="login/hush" element={<S><Hideable page="login"><SpaceLogin space="hush" /></Hideable></S>} />
        <Route path="login/glow" element={<S><Hideable page="login"><SpaceLogin space="glow" /></Hideable></S>} />
        <Route path="signup" element={<S><Hideable page="signup"><Signup /></Hideable></S>} />
        <Route path="in" element={<S><Hideable page="in"><StatesIndex /></Hideable></S>} />
        <Route path="in/:slug" element={<S><Hideable page="in"><StatePage /></Hideable></S>} />
        <Route path="*" element={<S><NotFound /></S>} />
      </Route>
    </Routes>
  );
}
