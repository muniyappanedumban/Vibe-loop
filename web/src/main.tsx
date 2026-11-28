import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import './index.css';
import App from './App';

import { loadMotion } from './motion';
loadMotion();
createRoot(document.getElementById('root')!).render(<StrictMode><App /></StrictMode>);
