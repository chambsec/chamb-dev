function handler(event) {
    var request = event.request;
    var uri = request.uri;

    if (!uri.startsWith('/command')) {
        return request;
    }

    // Asset paths: strip /command prefix so S3 serves from assets/
    if (/\.[a-zA-Z0-9]+$/.test(uri)) {
        request.uri = uri.slice('/command'.length);
        return request;
    }

    // SPA routes: rewrite to /command/index.html (unique cache key, avoids collision
    // with portfolio /index.html in the shared CloudFront distribution cache)
    request.uri = '/command/index.html';
    return request;
}
