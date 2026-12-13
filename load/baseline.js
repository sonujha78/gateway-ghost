import http from 'k6/http';
import { check } from 'k6';

const BASE = __ENV.BASE_URL || 'http://localhost:8080';

export const options = {
  scenarios: {
    steady: {
      executor: 'constant-arrival-rate',
      rate: 50,
      timeUnit: '1s',
      duration: __ENV.DURATION || '1m',
      preAllocatedVUs: 20,
      maxVUs: 100,
    },
  },
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<500'],
  },
};

export default function () {
  const customer = Math.floor(Math.random() * 100) + 1;
  const res = Math.random() < 0.2
    ? http.post(`${BASE}/orders`, JSON.stringify({ customer_id: customer, amount: 100 }),
        { headers: { 'Content-Type': 'application/json' } })
    : http.get(`${BASE}/orders?customer_id=${customer}`);
  check(res, { 'status is 2xx': (r) => r.status >= 200 && r.status < 300 });
}
