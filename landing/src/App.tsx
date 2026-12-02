import { Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import Home from './pages/Home';
import { FeatureDetail, FeaturesIndex } from './pages/Features';
import { Advertisers, Business, Creators } from './pages/Audience';
import { About, Help, Safety } from './pages/Company';
import Contact from './pages/Contact';
import { Cookies, Delivery, NotFound, Privacy, Refunds, Terms } from './pages/Legal';
import { Login, SpaceLogin, Signup } from './pages/Auth';
import { ChildSafety, DeleteAccount } from './pages/PlayPages';
import { ProductDetail, ProductsIndex } from './pages/Products';

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Home />} />
        <Route path="features" element={<FeaturesIndex />} />
        <Route path="features/:slug" element={<FeatureDetail />} />
        <Route path="products" element={<ProductsIndex />} />
        <Route path="products/:slug" element={<ProductDetail />} />
        <Route path="creators" element={<Creators />} />
        <Route path="business" element={<Business />} />
        <Route path="advertisers" element={<Advertisers />} />
        <Route path="safety" element={<Safety />} />
        <Route path="delete-account" element={<DeleteAccount />} />
        <Route path="child-safety" element={<ChildSafety />} />
        <Route path="about" element={<About />} />
        <Route path="help" element={<Help />} />
        <Route path="contact" element={<Contact />} />
        <Route path="privacy" element={<Privacy />} />
        <Route path="terms" element={<Terms />} />
        <Route path="cookies" element={<Cookies />} />
        <Route path="refund" element={<Refunds />} />
        <Route path="shipping" element={<Delivery />} />
        <Route path="login" element={<Login />} />
        <Route path="login/hush" element={<SpaceLogin space="hush" />} />
        <Route path="login/glow" element={<SpaceLogin space="glow" />} />
        <Route path="signup" element={<Signup />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
