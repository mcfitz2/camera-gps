//! Hotshoe shutter logger for a film camera.
//!
//! Always on: watches the flash-sync contact, records each shot in RTC
//! memory, and advertises so the phone can collect it (see [`ble`]). Shots
//! the phone hasn't acknowledged stay flagged in the advertisement until it
//! does. Only the BLE radio is started; Wi-Fi and 802.15.4 stay powered down.
//!
//! Wiring (XIAO ESP32-C6): hotshoe centre contact to D0 (GPIO0), shoe rail to
//! GND. The internal pull-up holds D0 high until the shutter fires. The user
//! LED lights while the phone is connected.
//!
//! D0 also picks up spikes shorter than a couple of microseconds, even with
//! nothing on the shoe, while a real X-contact closure always holds low for
//! tens of microseconds at least, even at 1/1000. A pulse counter with a
//! glitch filter tells the two apart (see [`watch`]).

#![no_std]
#![no_main]
#![deny(
    clippy::mem_forget,
    reason = "mem::forget is generally not safe to do with esp_hal types, especially those \
    holding buffers for the duration of a data transfer."
)]

mod ble;
mod shots;

use core::cell::RefCell;

use bt_hci::controller::ExternalController;
use embassy_executor::Spawner;
use embassy_futures::select::{select3, select4};
use embassy_sync::signal::Signal;
use embassy_time::{Duration, Timer};
use esp_backtrace as _;
use esp_hal::Persistable;
use esp_hal::clock::CpuClock;
use esp_hal::gpio::{Input, InputConfig, Level, Output, OutputConfig, Pull};
use esp_hal::pcnt::Pcnt;
use esp_hal::pcnt::channel::{CtrlMode, EdgeMode};
use esp_hal::pcnt::unit::Counter;
use esp_hal::peripherals::TIMG1;
use esp_hal::rng::{Rng, Trng, TrngSource};
use esp_hal::rtc_cntl::Rtc;
use esp_hal::timer::timg::{MwdtStage, TimerGroup, Wdt};
use esp_radio::ble::controller::BleConnector;
use log::{info, warn};
use trouble_host::prelude::*;

use shots::{Log, Shot};

extern crate alloc;

esp_bootloader_esp_idf::esp_app_desc!();

/// Contact bounce: a closure this soon after the contact opened is the same shot.
const DEBOUNCE: Duration = Duration::from_millis(150);
/// The pulse counter ignores lows shorter than this many APB cycles: 160 at
/// 40 MHz is 4 us. Bench spikes never reached 2 us; real shots always passed
/// 25 us, the filter's maximum.
const GLITCH_CYCLES: u16 = 160;
/// How long after D0 falls to look for a filtered pulse. A real closure has
/// passed the filter well before this.
const SETTLE: Duration = Duration::from_millis(2);

/// How long to keep recording without Bluetooth before resetting to retry it.
/// Shots survive the reset in RTC memory.
const BLE_RETRY: Duration = Duration::from_secs(300);
/// A stalled executor resets after this long; well above any blocking BLE call.
const WATCHDOG: u64 = 30;
/// How often the watchdog is fed.
const FEED: Duration = Duration::from_secs(5);

// SAFETY: plain integers and arrays of them; every bit pattern is a valid
// value, and `Log::is_valid` rejects garbage.
unsafe impl Persistable for Shot {}
unsafe impl Persistable for Log {}

#[esp_hal::ram(unstable(rtc_fast, persistent))]
static mut LOG: Log = Log::EMPTY;

#[esp_rtos::main]
async fn main(_spawner: Spawner) -> ! {
    esp_println::logger::init_logger_from_env();
    info!("reset reason {:?}", esp_hal::system::reset_reason());
    // The slowest clock the BLE controller runs at.
    let peripherals = esp_hal::init(esp_hal::Config::default().with_cpu_clock(CpuClock::_80MHz));
    let rtc = Rtc::new(peripherals.RTC_TIMER);
    let now_us = || rtc.time_since_power_up().as_micros();

    // SAFETY: the only reference to this static, taken once before anything
    // else can run.
    #[allow(clippy::deref_addrof, reason = "`&mut LOG` trips static_mut_refs")]
    let log = unsafe { &mut *&raw mut LOG };
    if log.is_valid() {
        info!("restart; {} pending", log.pending());
    } else {
        let boot_id = boot_id(peripherals.RNG, peripherals.ADC1);
        log.reset(boot_id);
        info!("power-up; boot id {boot_id:08x}");
    }

    esp_alloc::heap_allocator!(#[esp_hal::ram(reclaimed)] size: 65536);
    let timg0 = TimerGroup::new(peripherals.TIMG0);
    esp_rtos::start(timg0.timer0, peripherals.FROM_CPU_INTR0);

    let mut wdt = TimerGroup::new(peripherals.TIMG1).wdt;
    wdt.set_timeout(MwdtStage::Stage0, esp_hal::time::Duration::from_secs(WATCHDOG));
    wdt.enable();

    let mut shutter = Input::new(peripherals.GPIO0, InputConfig::default().with_pull(Pull::Up));
    let pcnt = Pcnt::new(peripherals.PCNT);
    let unit = &pcnt.unit0;
    unit.set_filter(Some(GLITCH_CYCLES)).expect("glitch filter within 1023 cycles");
    unit.clear();
    unit.channel0.set_edge_signal(shutter.peripheral_input());
    unit.channel0.set_ctrl_mode(CtrlMode::Keep, CtrlMode::Keep);
    unit.channel0.set_input_mode(EdgeMode::Increment, EdgeMode::Hold);
    unit.resume();
    let closures = &unit.counter;
    let mut led = Output::new(peripherals.GPIO15, Level::High, OutputConfig::default());
    let log = RefCell::new(log);
    let changed = Signal::new();
    let shared = ble::Shared { log: &log, changed: &changed, now_us: &now_us };

    let transport = match BleConnector::new(peripherals.BT, Default::default()) {
        Ok(t) => t,
        Err(e) => {
            // Keep recording shots, then reset to retry; the log survives it.
            warn!("bluetooth: {e:?}");
            select3(watch(&mut shutter, closures, &shared), Timer::after(BLE_RETRY), feed(&mut wdt)).await;
            warn!("restarting");
            esp_hal::system::software_reset()
        }
    };
    let controller = ExternalController::<_, 1>::new(transport);
    let mut resources: HostResources<_, DefaultPacketPool, { ble::CONNECTIONS_MAX }, { ble::L2CAP_CHANNELS_MAX }> =
        HostResources::new();
    let address = Address::random(static_address());
    info!("address {address:?}");
    let stack = trouble_host::new(controller, &mut resources).set_random_address(address).build();
    let mut runner = stack.runner();
    let server = ble::server();

    select4(
        async {
            if let Err(e) = runner.run().await {
                warn!("ble host: {e:?}");
            }
        },
        async {
            match &server {
                Some(server) => ble::serve(&stack, server, &shared, &mut led).await,
                None => Timer::after(BLE_RETRY).await,
            }
        },
        watch(&mut shutter, closures, &shared),
        feed(&mut wdt),
    )
    .await;
    // Only the BLE host stops; a reset keeps the pending shots.
    warn!("restarting");
    esp_hal::system::software_reset()
}

/// Records shots, skipping falls on D0 that the filtered `closures` counter
/// didn't see.
async fn watch(shutter: &mut Input<'_>, closures: &Counter<'_, 0>, shared: &ble::Shared<'_, '_>) -> ! {
    loop {
        if shutter.is_low() {
            shutter.wait_for_high().await;
            shared.log.borrow_mut().release((shared.now_us)());
            Timer::after(DEBOUNCE).await;
        }
        let before = closures.get();
        shutter.wait_for_low().await;
        let closed_at = (shared.now_us)();
        // The counter wraps, so only equality means nothing passed the filter.
        Timer::after(SETTLE).await;
        if closures.get() == before {
            info!("glitch ignored");
            continue;
        }
        {
            let mut log = shared.log.borrow_mut();
            let seq = log.record(closed_at);
            info!("shot #{seq}; {} pending", log.pending());
        }
        shared.changed.signal(());
        Timer::after(DEBOUNCE).await;
    }
}

/// Feeds the watchdog while the executor runs, so only a stall resets the chip.
async fn feed(wdt: &mut Wdt<TIMG1<'_>>) -> ! {
    loop {
        wdt.feed();
        Timer::after(FEED).await;
    }
}

/// A random boot id. The plain RNG is only pseudo-random until the radio
/// runs, and a repeated id makes the phone drop new shots as duplicates, so
/// this briefly borrows ADC noise as an entropy source.
fn boot_id(rng: esp_hal::peripherals::RNG<'_>, adc: esp_hal::peripherals::ADC1<'_>) -> u32 {
    let _source = TrngSource::new(rng, adc);
    match Trng::try_new() {
        Ok(trng) => trng.random(),
        Err(e) => {
            warn!("trng: {e:?}");
            Rng::new().random()
        }
    }
}

/// A static random address derived from the chip's MAC, so the phone sees
/// the same device every time. Little-endian; the top two bits mark it static.
fn static_address() -> [u8; 6] {
    let mac = esp_hal::efuse::base_mac_address();
    let mut addr = [0u8; 6];
    for (a, m) in addr.iter_mut().zip(mac.as_bytes().iter().rev()) {
        *a = *m;
    }
    addr[5] |= 0xc0;
    addr
}

/// Resets after a panic's backtrace prints; the shot log survives a reset, a halt loses every later shot.
#[unsafe(no_mangle)]
fn custom_halt() -> ! {
    esp_hal::system::software_reset()
}
