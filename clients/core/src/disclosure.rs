//! Which hosted services the brain sends the screen, text or audio to, read
//! from its `session.created` (provider, decider, stt), so the client says it
//! at the start of every run, as the Mac app's disclosure does. A brain can
//! use a company because its key is in the shell it was started from; this
//! line is where the user sees that.
//!
//! Same rule as the app (`Disclosure.recipient`): offline checks, push to
//! talk turned off and speech-to-text on this computer send nothing; a
//! self-hosted server (Ollama, LM Studio, vLLM, Nemotron, OpenAI-compatible)
//! is named only when its address is not loopback. Unlike the app, a vendor
//! this list does not know is named by its own id rather than left out. A
//! gateway reseller (Kourier, BharatCode, NeoNode) is always named by its own
//! brand: that company receives the screen whatever model it serves, and it is
//! never one of this computer's servers.

use std::net::IpAddr;

use crate::protocol::SessionCreated;

/// Specs that send nothing anywhere, including the speech models the brain
/// runs itself (audio/local_speech.py).
const OFFLINE: &[&str] = &[
    "local",
    "heuristic",
    "none",
    "fake",
    "off",
    "whisper-local",
    "parakeet",
    "canary",
    "whisper",
];

/// The company a vendor id stands for. The gateway resellers are not here
/// (`reseller`): they need a different label rule, not just a name.
fn company(vendor: &str) -> Option<&'static str> {
    Some(match vendor {
        "openrouter" => "OpenRouter",
        "openai" | "openai-responses" | "openai-realtime" | "realtime" | "openai-decisions" | "decisions"
        | "chatgpt" | "codex" => "OpenAI",
        "anthropic" | "claude" => "Anthropic",
        "gemini" | "google" | "gemini-live" | "gemini-computer-use" => "Google",
        "deepseek" => "DeepSeek",
        "dashscope" | "qwen" | "qwen-omni" => "Alibaba Cloud",
        "vercel" => "Vercel",
        "groq" => "Groq",
        "jev" | "typesafe" => "TypeSafe",
        _ => return None,
    })
}

/// An OpenAI-compatible gateway reseller, by vendor id. The reseller is the
/// recipient the user accepts: it is hosted wherever its model came from, and
/// unlike openrouter and vercel its model ids carry no company prefix, so the
/// routed form "X (Y model)" never applies to it.
fn reseller(vendor: &str) -> Option<&'static str> {
    Some(match vendor {
        "kourier" => "Kourier",
        "bharatcode" => "BharatCode",
        "neonode" => "NeoNode",
        _ => return None,
    })
}

/// The company behind a routed model id (`google/gemini-3.1-flash-lite`).
fn model_company(model: &str) -> Option<&'static str> {
    let (prefix, _) = model.split_once('/')?;
    Some(match prefix.to_ascii_lowercase().as_str() {
        "google" => "Google",
        "openai" => "OpenAI",
        "anthropic" => "Anthropic",
        "meta-llama" | "meta" => "Meta",
        "mistralai" | "mistral" => "Mistral",
        "qwen" => "Alibaba Cloud",
        "x-ai" | "xai" => "xAI",
        "deepseek" => "DeepSeek",
        "moonshotai" => "Moonshot AI",
        "z-ai" => "Zhipu AI",
        "amazon" => "Amazon",
        "microsoft" => "Microsoft",
        "cohere" => "Cohere",
        _ => return None,
    })
}

fn self_hosted(vendor: &str) -> Option<&'static str> {
    Some(match vendor {
        "ollama" => "Ollama",
        "lmstudio" => "LM Studio",
        "vllm" => "vLLM",
        "nemotron" => "Nemotron",
        "openai-compatible" => "OpenAI-compatible",
        _ => return None,
    })
}

/// The host of `url`, without scheme, credentials, port or IPv6 brackets.
fn host(url: &str) -> &str {
    let rest = url.split_once("://").map_or(url, |(_, r)| r);
    let authority = rest.split(['/', '?', '#']).next().unwrap_or("");
    let authority = authority.rsplit_once('@').map_or(authority, |(_, a)| a);
    if let Some(v6) = authority.strip_prefix('[') {
        return v6.split(']').next().unwrap_or("");
    }
    authority.split(':').next().unwrap_or("")
}

fn is_loopback(host: &str) -> bool {
    host.eq_ignore_ascii_case("localhost") || host.parse::<IpAddr>().is_ok_and(|ip| ip.is_loopback())
}

/// Who `spec` sends data to; None when it stays on this computer.
/// `base_url`: a self-hosted vendor's address as the brain reads it (None:
/// not known here). Only a self-hosted vendor is asked for one, so a reseller
/// is named whatever its address is.
pub fn recipient(spec: &str, base_url: &dyn Fn(&str) -> Option<String>) -> Option<String> {
    let spec = spec.trim();
    if spec.is_empty() {
        return None;
    }
    let (vendor, rest) = spec.split_once(':').unwrap_or((spec, ""));
    let vendor = vendor.trim().to_ascii_lowercase();
    let rest = rest.trim();
    if OFFLINE.contains(&vendor.as_str()) {
        return None;
    }
    if vendor == "structured" {
        return recipient(rest, base_url); // structured:<provider spec>
    }
    if (vendor == "jev" || vendor == "typesafe") && rest.to_ascii_lowercase().starts_with("openrouter:") {
        return Some("OpenRouter".into());
    }
    if let Some(label) = self_hosted(&vendor) {
        return match base_url(&vendor).filter(|u| !u.trim().is_empty()) {
            Some(url) if is_loopback(host(url.trim())) => None,
            Some(url) => Some(format!("the {label} server at {}", host(url.trim()))),
            // Ollama, LM Studio, vLLM and Nemotron default to this computer.
            None if vendor != "openai-compatible" => None,
            None => Some(format!("the {label} server set in the brain's config")),
        };
    }
    if let Some(name) = reseller(&vendor) {
        // A reseller is named by its own brand, with no upstream suffix, and a
        // base URL never makes it one of this computer's servers.
        return Some(name.into());
    }
    let Some(company) = company(&vendor) else {
        return Some(vendor); // unknown here: say what the brain said
    };
    match model_company(rest) {
        Some(routed) if routed != company => Some(format!("{company} ({routed} model)")),
        _ => Some(company.into()),
    }
}

/// The brain itself, when `brain_url` is not on this computer: the screen
/// goes to that machine before any model sees it.
pub fn brain_recipient(brain_url: &str) -> Option<String> {
    let host = host(brain_url.trim());
    (!host.is_empty() && !is_loopback(host)).then(|| format!("the brain at {host}"))
}

/// `MIRAYOU_<VENDOR>_BASE_URL` from this environment: what a brain
/// started from the same shell reads first. No vendor is hardcoded here, so a
/// vendor added to the brain (`kourier`, `bharatcode`, `neonode`) already has
/// its variable; only `self_hosted` vendors are ever asked for one.
pub fn env_base_url(vendor: &str) -> Option<String> {
    let name = env_var_name(vendor);
    // The new prefix first, then the name the same variable had before the
    // rename: only names are translated, never a value into any output.
    std::env::var(&name)
        .or_else(|_| std::env::var(name.replacen("MIRAYOU_", "FREEFALL_", 1)))
        .ok()
        .filter(|v| !v.is_empty())
}

/// The name `env_base_url` reads for `vendor`, spelled as the brain spells it
/// (upper case, hyphens as underscores). Only the name is read, never a key.
fn env_var_name(vendor: &str) -> String {
    // Short lines: the public export renames the prefix, and rustfmt must lay
    // this out the same before and after.
    let upper = vendor.to_ascii_uppercase().replace('-', "_");
    format!("MIRAYOU_{upper}_BASE_URL")
}

/// Who receives what: each hosted service with the brain's jobs that send
/// to it, in the order planner, safety check, speech-to-text.
fn recipients_with_jobs(
    created: &SessionCreated,
    base_url: &dyn Fn(&str) -> Option<String>,
) -> Vec<(String, Vec<&'static str>)> {
    // A job the brain did not report (an older brain) may leave the computer:
    // it is named as unknown. Speech-to-text the brain keeps here is not a job.
    let stt = if created.voice_local == Some(true) {
        Some(None)
    } else {
        created.stt.as_deref().map(Some)
    };
    let jobs = [
        ("planner", created.provider.as_deref().map(Some)),
        ("safety check", created.decider.as_deref().map(Some)),
        ("speech-to-text", stt),
    ];
    let mut to: Vec<(String, Vec<&'static str>)> = Vec::new();
    for (job, spec) in jobs {
        let name = match spec {
            None => "an unknown service".to_string(),
            Some(spec) => match spec.and_then(|s| recipient(s, base_url)) {
                Some(name) => name,
                None => continue,
            },
        };
        match to.iter_mut().find(|(n, _)| *n == name) {
            Some((_, js)) => js.push(job),
            None => to.push((name, vec![job])),
        }
    }
    to
}

/// The hosted services the brain sends to, as the consent step names them.
/// Empty when everything stays on this computer.
pub fn recipients(created: &SessionCreated, base_url: &dyn Fn(&str) -> Option<String>) -> Vec<String> {
    recipients_with_jobs(created, base_url)
        .into_iter()
        .map(|(name, _)| name)
        .collect()
}

/// One line for the start of a run: who receives what.
pub fn line(created: &SessionCreated, base_url: &dyn Fn(&str) -> Option<String>) -> String {
    let to = recipients_with_jobs(created, base_url);
    if to.is_empty() {
        return "hosted services: none, the brain's planner, safety check and speech-to-text stay on this computer"
            .into();
    }
    let parts: Vec<String> = to.iter().map(|(n, js)| format!("{n} ({})", js.join(", "))).collect();
    format!(
        "hosted services the brain sends screen, text or audio to: {}",
        parts.join("; ")
    )
}

#[cfg(test)]
mod tests {
    use super::*;

    fn none(_: &str) -> Option<String> {
        None
    }

    fn created(provider: &str, decider: &str, stt: &str, voice_local: bool) -> SessionCreated {
        SessionCreated {
            session: "s".into(),
            brain: "mirayou/0.2".into(),
            provider: Some(provider.into()),
            decider: Some(decider.into()),
            stt: Some(stt.into()),
            voice_local: Some(voice_local),
            owner_proof: None,
        }
    }

    #[test]
    fn a_key_in_the_shell_shows_up_as_a_named_company() {
        let c = created(
            "anthropic:claude-sonnet-5",
            "openai:gpt-6-luna",
            "openai:gpt-4o-mini-transcribe",
            false,
        );
        assert_eq!(
            line(&c, &none),
            "hosted services the brain sends screen, text or audio to: Anthropic (planner); \
             OpenAI (safety check, speech-to-text)"
        );
    }

    #[test]
    fn recipients_are_the_companies_the_line_names() {
        let c = created(
            "anthropic:claude-sonnet-5",
            "openai:gpt-6-luna",
            "openai:gpt-4o-mini-transcribe",
            false,
        );
        assert_eq!(recipients(&c, &none), ["Anthropic", "OpenAI"]);
        let local = created("ollama:qwen2.5vl:7b", "local", "off", false);
        assert!(recipients(&local, &none).is_empty());
    }

    #[test]
    fn an_older_brain_that_does_not_say_is_named_as_unknown() {
        let mut old = created("ollama:qwen2.5vl:7b", "local", "", false);
        old.stt = None;
        old.voice_local = None;
        assert_eq!(
            line(&old, &none),
            "hosted services the brain sends screen, text or audio to: an unknown service (speech-to-text)"
        );
        old.voice_local = Some(true);
        assert!(line(&old, &none).starts_with("hosted services: none"));
    }

    #[test]
    fn offline_jobs_and_local_voice_are_not_named() {
        let c = created("ollama:qwen2.5vl:7b", "local", "openai:gpt-4o-mini-transcribe", true);
        assert_eq!(
            line(&c, &none),
            "hosted services: none, the brain's planner, safety check and speech-to-text stay on this computer"
        );
        let off = created("openrouter:google/gemini-3.1-flash-lite", "local", "off", false);
        assert_eq!(
            line(&off, &none),
            "hosted services the brain sends screen, text or audio to: OpenRouter (Google model) (planner)"
        );
    }

    #[test]
    fn specs_name_their_company_like_the_app() {
        assert_eq!(recipient("openai:gpt-6-luna", &none).as_deref(), Some("OpenAI"));
        assert_eq!(
            recipient("structured:openrouter:google/gemini-2.5-flash", &none).as_deref(),
            Some("OpenRouter (Google model)")
        );
        assert_eq!(
            recipient("jev:openrouter:typesafe/jev-1.14", &none).as_deref(),
            Some("OpenRouter")
        );
        assert_eq!(recipient("jev", &none).as_deref(), Some("TypeSafe"));
        assert_eq!(recipient("groq:whisper-large-v3", &none).as_deref(), Some("Groq"));
        assert_eq!(recipient("whisper-local", &none), None);
        for local in ["parakeet:v3", "canary:180m-flash", "whisper:small", "off"] {
            assert_eq!(recipient(local, &none), None, "{local}");
        }
        assert_eq!(recipient("someco:model", &none).as_deref(), Some("someco"));
    }

    #[test]
    fn self_hosted_servers_are_named_only_off_this_computer() {
        let lan = |_: &str| Some("http://gpu-box.lan:8000/v1".to_string());
        let lo = |_: &str| Some("http://127.0.0.1:11434".to_string());
        let v6 = |_: &str| Some("http://[::1]:8000/v1".to_string());
        assert_eq!(recipient("nemotron", &none), None);
        assert_eq!(recipient("ollama:qwen2.5vl:7b", &lo), None);
        assert_eq!(recipient("vllm:x", &v6), None);
        assert_eq!(
            recipient("nemotron", &lan).as_deref(),
            Some("the Nemotron server at gpu-box.lan")
        );
        assert_eq!(
            recipient("openai-compatible:x", &none).as_deref(),
            Some("the OpenAI-compatible server set in the brain's config")
        );
    }

    #[test]
    fn a_brain_on_another_machine_is_a_recipient() {
        assert_eq!(
            brain_recipient("ws://gpu-box.lan:8765/v1/session").as_deref(),
            Some("the brain at gpu-box.lan")
        );
        assert_eq!(brain_recipient("ws://127.0.0.1:8765/v1/session"), None);
        assert_eq!(brain_recipient("ws://[::1]:8765/v1/session"), None);
        assert_eq!(brain_recipient("ws://localhost:8765/v1/session"), None);
    }

    #[test]
    fn the_gateway_resellers_are_named_in_plain_words() {
        for (spec, name) in [
            ("kourier:deepseek-v4.1-flash", "Kourier"),
            ("bharatcode:qwen3-vl-32b", "BharatCode"),
            ("neonode:gemini-3.1-flash", "NeoNode"),
            ("structured:kourier:deepseek-v4.1-flash", "Kourier"),
            // A bare vendor id with no model after it still names the service.
            ("kourier", "Kourier"),
        ] {
            assert_eq!(recipient(spec, &none).as_deref(), Some(name), "{spec}");
        }
    }

    #[test]
    fn a_reseller_is_not_a_router_and_not_a_local_server() {
        // The "(upstream model)" form is for openrouter and vercel only: a
        // reseller is the recipient whatever its model id looks like.
        assert_eq!(
            recipient("kourier:google/gemini-3.1-flash", &none).as_deref(),
            Some("Kourier")
        );
        assert_eq!(recipient("neonode:openai/gpt-5.2", &none).as_deref(), Some("NeoNode"));
        // A base URL on this computer is only read for a self-hosted vendor,
        // so none of these can silently pass as "on this computer".
        let lo = |_: &str| Some("http://127.0.0.1:8000/v1".to_string());
        for vendor in [
            "kourier:deepseek-v4.1-flash",
            "bharatcode:qwen3-vl-32b",
            "neonode:gemini-3.1-flash",
        ] {
            assert_eq!(
                recipient(vendor, &lo).as_deref(),
                recipient(vendor, &none).as_deref(),
                "{vendor}"
            );
            assert!(recipient(vendor, &lo).is_some(), "{vendor} sends off this computer");
        }
    }

    #[test]
    fn a_reseller_job_is_a_recipient_consent_asks_for() {
        let c = created(
            "kourier:deepseek-v4.1-flash",
            "local",
            "neonode:whisper-large-v3",
            false,
        );
        assert_eq!(recipients(&c, &none), ["Kourier", "NeoNode"]);
        assert_eq!(
            line(&c, &none),
            "hosted services the brain sends screen, text or audio to: Kourier (planner); \
             NeoNode (speech-to-text)"
        );
    }

    #[test]
    fn the_existing_vendors_still_map_as_before() {
        for (spec, name) in [
            ("openai:gpt-6-luna", "OpenAI"),
            ("openrouter:google/gemini-3.1-flash-lite", "OpenRouter (Google model)"),
            ("vercel:anthropic/claude-sonnet-5", "Vercel (Anthropic model)"),
            ("gemini:gemini-3.5-pro", "Google"),
            ("deepseek:deepseek-v4", "DeepSeek"),
            ("anthropic:claude-sonnet-5", "Anthropic"),
        ] {
            assert_eq!(recipient(spec, &none).as_deref(), Some(name), "{spec}");
        }
        // Ollama stays self-hosted: nothing leaves this computer unless the
        // shell points it somewhere else.
        assert_eq!(recipient("ollama:qwen2.5vl:7b", &none), None);
        let lan = |_: &str| Some("http://gpu-box.lan:8000/v1".to_string());
        assert_eq!(
            recipient("ollama:qwen2.5vl:7b", &lan).as_deref(),
            Some("the Ollama server at gpu-box.lan")
        );
    }

    #[test]
    fn every_vendor_has_its_own_base_url_name() {
        // The brain's spelling: upper case, hyphens as underscores. Nothing is
        // hardcoded per vendor, so a vendor the brain adds resolves here too.
        for (vendor, name) in [
            ("kourier", "MIRAYOU_KOURIER_BASE_URL"),
            ("bharatcode", "MIRAYOU_BHARATCODE_BASE_URL"),
            ("neonode", "MIRAYOU_NEONODE_BASE_URL"),
            ("openai-compatible", "MIRAYOU_OPENAI_COMPATIBLE_BASE_URL"),
        ] {
            assert_eq!(env_var_name(vendor), name);
        }
    }
}
