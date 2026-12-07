import rateLimit from 'express-rate-limit';
import helmet from 'helmet';
import { env } from '../config/env.js';

/**
 * Strict Content-Security-Policy and HTTP hardening headers.
 */
export const securityHeaders = helmet({
  contentSecurityPolicy: {
    directives: {
      defaultSrc: ["'self'"],
      scriptSrc: ["'self'"],
      styleSrc: ["'self'"],
      imgSrc: ["'self'", 'data:'],
      connectSrc: ["'self'", env.allowedOrigin],
      objectSrc: ["'none'"],
      frameAncestors: ["'none'"],
      baseUri: ["'self'"],
    },
  },
  crossOriginEmbedderPolicy: true,
});

/**
 * Enforce strict Origin checks for browser requests and CORS preflight.
 */
export function enforceOrigin(req, res, next) {
  const origin = req.headers.origin;
  const allowedOrigins = env.allowedOrigin.split(',').map((o) => o.trim());

  if (origin) {
    if (!allowedOrigins.includes(origin)) {
      res.status(403).json({ error: 'Origin not allowed.' });
      return;
    }
    res.setHeader('Access-Control-Allow-Origin', origin);
    res.setHeader('Vary', 'Origin');
    res.setHeader('Access-Control-Allow-Methods', 'GET,POST,DELETE,OPTIONS');
    res.setHeader('Access-Control-Allow-Headers', 'Content-Type');
  }

  if (req.method === 'OPTIONS') {
    res.status(204).end();
    return;
  }

  next();
}

export const apiRateLimiter = rateLimit({
  windowMs: 60 * 1000,
  max: 60,
  standardHeaders: true,
  legacyHeaders: false,
  message: { error: 'Too many requests, please retry shortly.' },
});

/**
 * Prevent browsers and intermediary proxies from caching sensitive legal/PII API payloads.
 */
export function noStoreCache(_req, res, next) {
  res.setHeader('Cache-Control', 'no-store, no-cache, must-revalidate, private');
  res.setHeader('Pragma', 'no-cache');
  next();
}

