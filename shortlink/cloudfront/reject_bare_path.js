// replaced at build time by HTML template
const landingHtml = __LANDING_HTML__

function handler(event) {
    const request = event.request
    if (request.method !== "GET") {
        return request
    }

    const path = request.uri.split("/")
    if (path.length === 2 && /^[A-Za-z0-9]{6}$/.test(path[1])) {
        return request
    }

    return {
        statusCode: request.uri === "/" ? 200 : 404,
        headers: { "content-type": { value: "text/html; charset=utf-8" } },
        body: landingHtml,
    }
}
