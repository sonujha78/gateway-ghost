import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    steady: {
      executor: 'constant-arrival-rate',
      rate: 40,
      timeUnit: '1s',
      duration: '1m',
      preAllocatedVUs: 50,
      maxVUs: 200,
    },
  },
  thresholds: { http_req_failed: ['rate<0.01'], http_req_duration: ['p(95)<500'] },
};

export default function () {
  const customer = 1000 + Math.floor(Math.random() * 200000);
  const res = http.get(`http://localhost:8080/orders?customer_id=${customer}`);
  check(res, {
    'status is 200': (r) => r.status === 200,
    'not 504': (r) => r.status !== 504,
    'not 503': (r) => r.status !== 503,
  });
}
