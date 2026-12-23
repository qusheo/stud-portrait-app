// Тест управляет порядком ответов сервиса без таймеров.
export function deferred() {
    let resolve;
    const promise = new Promise(done => {
        resolve = done;
    });
    return { promise, resolve };
}
