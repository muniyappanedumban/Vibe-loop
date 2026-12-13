import { startPlainNames } from './plainNames';
import { API_URL } from './api';
import { StrictMode } from 'react';
import { StepUpSheet } from './StepUp';
import { createRoot } from 'react-dom/client';
import './fonts/fonts.css';
import './index.css';
import './motion/motions.css';
import App from './App';

createRoot(document.getElementById('root')!).render(<StrictMode><App /><StepUpSheet /></StrictMode>);

void startPlainNames(API_URL);
