import type React from 'react';
import { WebPromo } from './components/WebPromo';
import { Route, Routes, useLocation } from 'react-router-dom';
import { pathHidden, useSiteLook } from './lib/siteLook';
import { Layout } from './components/Layout';
import Home from './pages/Home';
import { FeatureDetail, FeaturesIndex } from './pages/Features';
import { Advertisers, Business, Creators } from './pages/Audience';
import { About, Help, Safety } from './pages/Company';
import Contact from './pages/Contact';
import { Enterprise } from './pages/Enterprise';
import { StatePage, StatesIndex } from './pages/States';
import { Find } from './pages/Find';
import { Cookies, Delivery, Grievance, HouseRules, NotFound, Privacy, Refunds, Terms } from './pages/Legal';
import { Login, SpaceLogin, Signup } from './pages/Auth';
import { ChildSafety, DeleteAccount, Licences } from './pages/PlayPages';
import { Download } from './pages/Download';
import { ProductDetail, ProductsIndex } from './pages/Products';
import { Accessibility, Compare, Partners, Press, Status, Stories } from './pages/More';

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
        <Route path="features" element={<Hideable page="features"><><FeaturesIndex /><WebPromo page="features" /></></Hideable>} />
        <Route path="features/:slug" element={<Hideable page="features"><FeatureDetail /></Hideable>} />
        <Route path="products" element={<Hideable page="products"><><ProductsIndex /><WebPromo page="products" /></></Hideable>} />
        <Route path="products/:slug" element={<Hideable page="products"><ProductDetail /></Hideable>} />
        <Route path="creators" element={<Hideable page="creators"><><Creators /><WebPromo page="creators" /></></Hideable>} />
        <Route path="business" element={<Hideable page="business"><><Business /><WebPromo page="business" /></></Hideable>} />
        <Route path="enterprise" element={<EnterpriseGate />} />
        <Route path="advertisers" element={<Hideable page="advertisers"><><Advertisers /><WebPromo page="advertisers" /></></Hideable>} />
        <Route path="safety" element={<Safety />} />
        <Route path="delete-account" element={<DeleteAccount />} />
        <Route path="child-safety" element={<ChildSafety />} />
        <Route path="licences" element={<Licences />} />
        <Route path="download" element={<Download />} />
        <Route path="about" element={<Hideable page="about"><><About /><WebPromo page="about" /></></Hideable>} />
        <Route path="help" element={<Help />} />
        <Route path="find" element={<Find />} />
        <Route path="contact" element={<Hideable page="contact"><Contact /></Hideable>} />
        <Route path="compare" element={<Compare />} />
        <Route path="press" element={<Press />} />
        <Route path="status" element={<Status />} />
        <Route path="accessibility" element={<Accessibility />} />
        <Route path="partners" element={<Partners />} />
        <Route path="stories" element={<Stories />} />
        <Route path="privacy" element={<Privacy />} />
        <Route path="terms" element={<Terms />} />
        <Route path="house-rules" element={<HouseRules />} />
        <Route path="grievance" element={<Grievance />} />
        <Route path="cookies" element={<Cookies />} />
        <Route path="refund" element={<Refunds />} />
        <Route path="shipping" element={<Delivery />} />
        <Route path="login" element={<Hideable page="login"><Login /></Hideable>} />
        <Route path="login/hush" element={<Hideable page="login"><SpaceLogin space="hush" /></Hideable>} />
        <Route path="login/glow" element={<Hideable page="login"><SpaceLogin space="glow" /></Hideable>} />
        <Route path="signup" element={<Hideable page="signup"><Signup /></Hideable>} />
        <Route path="in" element={<Hideable page="in"><StatesIndex /></Hideable>} />
        <Route path="in/:slug" element={<Hideable page="in"><StatePage /></Hideable>} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
