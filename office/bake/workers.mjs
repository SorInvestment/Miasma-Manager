// Splits a job among the processor's cores.
import { availableParallelism } from 'node:os';
import { Worker, isMainThread, parentPort, workerData } from 'node:worker_threads';

if (!isMainThread && workerData?.job) {
  // Without await, because the job may need this file too.
  import(workerData.job).then(({ default: start }) => start(workerData.data)).then((run) => {
    parentPort.on('message', ([from, to]) => { run(from, to); parentPort.postMessage(to); });
    parentPort.postMessage(0);
  });
}

/** job: a module whose default export takes data and returns run(from, to). Results go into shared arrays in data. */
export function share(job, data, count, slices = 200) {
  const size = Math.ceil(count / slices);
  let next = 0;
  return Promise.all(Array.from({ length: availableParallelism() }, () => new Promise((done, fail) => {
    const worker = new Worker(new URL(import.meta.url), { workerData: { job, data } });
    worker.on('error', fail);
    worker.on('message', () => {
      if (next >= count) return worker.terminate().then(done);
      worker.postMessage([next, Math.min(count, next + size)]);
      next += size;
    });
  })));
}

/** Copy a list into memory that all cores can read. */
export function sharedCopy(Type, list) {
  const copy = new Type(new SharedArrayBuffer(list.length * Type.BYTES_PER_ELEMENT));
  copy.set(list);
  return copy;
}
