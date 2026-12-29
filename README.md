# shazam-blood

Shazam audio signatures, recognition and catalog access for Blood 0.0.25. The fingerprint pipeline runs in Blood with the first-party `audio` FFT. FFmpeg decodes encoded audio. Curl performs HTTP over its configured TLS backend and trust store, with certificate verification enabled.

## Install

Add the package to your Blood manifest. Substitute the full commit SHA you intend to use, then run `blood pkg lock`.

```blood
deps: [
    Dep {
        name: "shazam"
        source: .Git { url: "https://github.com/alexgorbatchev/shazam-blood.git", rev: "<commit SHA>" }
        caps: [.Process, .Clock, .Random, .Fs, .Env]
    }
]
grants: [Grant { via: ["shazam", "audio"], caps: [.Fs] }]
```

The consumer must grant the corresponding capabilities in its own manifest. Recognition from an existing signature needs no FFmpeg. Raw PCM signature generation needs no subprocess or network access.

## Recognize a file

```blood
let client = shazam.Client.new(shazam.Config {})?
let response = client.recognize_file(path)?
if shazam.recognition_track(response.document()?) is .Some(track) {
    // Use track.title, track.subtitle, and track.key.
}
```

The caller of recognition supplies `std.sys.Process`, `std.sys.Clock`, `std.sys.Random`, `std.sys.Fs`, and `std.sys.Env`. Catalog calls require `Process` and `Clock`. Configure endpoints, executable paths, proxy, request headers, and per-attempt timeout through `Config`.

## API

- `Generator` consumes incremental mono signed 16-bit PCM at 16 kHz. `Signature` supports binary and data URI encoding and decoding. `signature_from_pcm` normalizes sample rate and downmixes interleaved PCM before taking the recognition excerpt.
- `Client.signature_file` decodes a local file with FFmpeg and generates its recognition signature without an HTTP request. It returns `.None` when fewer than 128 normalized samples are available.
- `Client.recognize_file`, `recognize_bytes`, `recognize_pcm`, and `recognize_signature` return a `Response`. PCM shorter than 128 normalized samples yields a no-match response without an HTTP request.
- `search_track`, `search_artist`, `track_about`, `artist_about`, `artist_albums`, `search_album`, `related_tracks`, `listening_counter`, `listening_counter_many`, and `youtube_data` provide catalog access.
- `locations` caches chart metadata per client. `chart_playlist`, `chart_tracks`, and `playlist_tracks` support world, country, city, and genre charts.
- `Response.json` preserves the response text, including unknown fields and the original representation of numbers. `Response.document()` opens it in Blood's JSON reader. `recognition_track` and `TrackInfo.from_node` extract common fields and provider links.

The client is synchronous. Each subprocess is time-bounded. HTTP defaults to five attempts for transient network errors and statuses 429, 500, 502, 503 and 504, with exponential backoff. Redirects are surfaced as HTTP errors. Responses are limited to 16 MiB and decoded audio to 64 MiB. Live service behavior can change independently of the library.

## Develop

Install Blood 0.0.25, Clang, curl, FFmpeg, Python 3, and just. Run `just setup`, then `just check`. Tests use generated PCM and WAV, a Go-derived signature golden, and a loopback-only HTTP fixture.

## License

MIT. The recognition client follows [shazam-rust](https://github.com/alexgorbatchev/shazam-rust), with compatibility evidence from [goshazam](https://github.com/alexgorbatchev/goshazam). See [LICENSE](LICENSE) for copyright and ShazamIO attribution.
