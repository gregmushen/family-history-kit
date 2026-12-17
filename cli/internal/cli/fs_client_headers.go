// Copyright 2026 Greg Mushen and contributors. Licensed under Apache-2.0. See LICENSE.
//
// Hand-authored. Makes outbound requests look like the FamilySearch web app's
// XHR calls rather than a browser page navigation.
//
// Background, all verified against the live API on 2026-08-01:
//
//	curl, no User-Agent                    -> 403, Imperva Incapsula challenge page
//	curl, Chrome UA, Authorization: Bearer -> 200 (HTTP/1.1 and HTTP/2 both fine)
//
// So the gate is the User-Agent, not the TLS fingerprint. The generated client
// builds its transport with surf's Chrome impersonation, which supplies both a
// Chrome fingerprint AND a full set of browser navigation headers:
//
//	Accept: text/html,application/xhtml+xml,...
//	Sec-Fetch-Dest: document
//	Sec-Fetch-Mode: navigate
//	Upgrade-Insecure-Requests: 1
//
// Those describe a top-level page load, so the server answers with HTML and the
// CLI reports "API returned HTML instead of JSON". Worse, surf injects them
// inside its RoundTripper, after the request headers are set, so they cannot be
// overridden from Config.Headers.
//
// Fix: replace the transport with a plain net/http one. That drops surf's
// header injection (and its TLS fingerprint, which the probe above shows is not
// needed), leaving Config.Headers authoritative. `printing-press
// probe-reachability` independently classified this API as standard_http with
// needs_browser_capture: false, which matches.
//
// Registered through registerClientHook rather than editing the generated
// client.go, so it survives `generate --force`.

package cli

import (
	"net"
	"net/http"
	"time"

	"familysearch-pp-cli/internal/client"
)

// chromeUserAgent is the minimum needed to clear Incapsula.
const chromeUserAgent = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) " +
	"AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

// fsXHRHeaders mirror what familysearch.org's own frontend sends on API calls.
//
// Accept lists application/session-v1+json explicitly: the ident-session
// endpoint (/service/ident/session/sessions/CURRENT) answers 406 Not Acceptable
// to both application/json and */*, and only serves its own vendor media type.
// Verified 2026-08-01.
var fsXHRHeaders = map[string]string{
	"User-Agent":      chromeUserAgent,
	"Accept":          "application/json, application/session-v1+json, text/plain",
	"Accept-Language": "en-US,en;q=0.9",
	"Sec-Fetch-Dest":  "empty",
	"Sec-Fetch-Mode":  "cors",
	"Sec-Fetch-Site":  "same-origin",
	"Referer":         "https://www.familysearch.org/tree/pedigree/portrait",
}

func newPlainTransport() *http.Transport {
	return &http.Transport{
		Proxy: http.ProxyFromEnvironment,
		DialContext: (&net.Dialer{
			Timeout:   30 * time.Second,
			KeepAlive: 30 * time.Second,
		}).DialContext,
		ForceAttemptHTTP2:     true,
		MaxIdleConns:          64,
		MaxIdleConnsPerHost:   32,
		IdleConnTimeout:       90 * time.Second,
		TLSHandshakeTimeout:   15 * time.Second,
		ExpectContinueTimeout: 1 * time.Second,
	}
}

func init() {
	registerClientHook(func(c *client.Client) error {
		if c == nil {
			return nil
		}
		// Drop surf's impersonating transport so its navigation headers stop
		// overriding ours. Keep the client's own timeout and cookie jar.
		if c.HTTPClient != nil {
			c.HTTPClient.Transport = newPlainTransport()
		}
		if c.Config == nil {
			return nil
		}
		if c.Config.Headers == nil {
			c.Config.Headers = map[string]string{}
		}
		// Never clobber an operator-supplied override from config.toml.
		for k, v := range fsXHRHeaders {
			if _, ok := c.Config.Headers[k]; !ok {
				c.Config.Headers[k] = v
			}
		}
		return nil
	})
}
