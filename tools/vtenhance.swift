// vtenhance: dobra os quadros por segundo de um vídeo com a IA de vídeo do macOS
// (VTFrameRateConversion, macOS 26+). Cria quadros novos no meio do movimento em vez de repetir quadros.
// Saída: vídeo HEVC de alta qualidade, sem áudio (o conversor junta o áudio e codifica o formato final).
//
// uso: vtenhance --check                 -> {"fps": true|false}
//      vtenhance <entrada> <saida.mov>   -> progresso em stdout: "PROG 0.123"
import AVFoundation
import CoreMedia
import Foundation
import VideoToolbox

func fail(_ msg: String) -> Never {
    FileHandle.standardError.write((msg + "\n").data(using: .utf8)!)
    exit(1)
}

func makePool(_ attrs: [String: Any], width: Int, height: Int) -> CVPixelBufferPool {
    var a = attrs
    a[kCVPixelBufferWidthKey as String] = width
    a[kCVPixelBufferHeightKey as String] = height
    if a[kCVPixelBufferIOSurfacePropertiesKey as String] == nil { a[kCVPixelBufferIOSurfacePropertiesKey as String] = [:] as [String: Any] }
    var pool: CVPixelBufferPool?
    CVPixelBufferPoolCreate(nil, nil, a as CFDictionary, &pool)
    guard let p = pool else { fail("não foi possível criar buffers \(width)x\(height)") }
    return p
}

func newBuffer(_ pool: CVPixelBufferPool) -> CVPixelBuffer {
    var b: CVPixelBuffer?
    CVPixelBufferPoolCreatePixelBuffer(nil, pool, &b)
    guard let buf = b else { fail("sem memória para o quadro") }
    return buf
}

func wait<T>(_ f: @escaping () async throws -> T) -> T? {
    let sem = DispatchSemaphore(value: 0)
    var out: T?
    Task { out = try? await f(); sem.signal() }
    sem.wait()
    return out
}

let args = CommandLine.arguments
if args.count > 1 && args[1] == "--check" {
    print("{\"fps\": \(VTFrameRateConversionConfiguration.isSupported)}")
    exit(0)
}
guard args.count >= 3 else { fail("uso: vtenhance <entrada> <saida.mov>") }

func work() {
    let asset = AVURLAsset(url: URL(fileURLWithPath: args[1]))
    guard let vtrack = wait({ try await asset.loadTracks(withMediaType: .video).first }) ?? nil else { fail("o arquivo não tem vídeo") }
    let duration = wait({ try await asset.load(.duration) }) ?? .zero
    let natural = wait({ try await vtrack.load(.naturalSize) }) ?? .zero
    let transform = wait({ try await vtrack.load(.preferredTransform) }) ?? .identity
    let nominal = wait({ try await vtrack.load(.nominalFrameRate) }) ?? 30
    let w = Int(natural.width), h = Int(natural.height)
    guard w > 0, h > 0 else { fail("tamanho do vídeo desconhecido") }

    guard VTFrameRateConversionConfiguration.isSupported,
          let config = VTFrameRateConversionConfiguration(frameWidth: w, frameHeight: h, usePrecomputedFlow: false,
                                                          qualityPrioritization: .quality,
                                                          revision: VTFrameRateConversionConfiguration.defaultRevision)
    else { fail("a interpolação de quadros não está disponível para \(w)x\(h) neste Mac") }
    let processor = VTFrameProcessor()
    do { try processor.startSession(configuration: config) } catch { fail("interpolação indisponível: \(error.localizedDescription)") }

    let reader = try! AVAssetReader(asset: asset)
    let rout = AVAssetReaderTrackOutput(track: vtrack, outputSettings: [
        kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange,
        kCVPixelBufferIOSurfacePropertiesKey as String: [:] as [String: Any],
    ])
    rout.alwaysCopiesSampleData = false
    reader.add(rout)

    let srcPool = makePool(config.sourcePixelBufferAttributes, width: w, height: h)
    let midPool = makePool(config.destinationPixelBufferAttributes, width: w, height: h)
    let encAttrs: [String: Any] = [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange]
    let encPool = makePool(encAttrs, width: w, height: h)
    var xfer: VTPixelTransferSession?
    VTPixelTransferSessionCreate(allocator: nil, pixelTransferSessionOut: &xfer)
    guard let transfer = xfer else { fail("VTPixelTransferSession") }
    func convert(_ src: CVPixelBuffer, _ pool: CVPixelBufferPool) -> CVPixelBuffer {
        let dst = newBuffer(pool)
        let st = VTPixelTransferSessionTransferImage(transfer, from: src, to: dst)
        if st != noErr { fail("conversão de quadro falhou (\(st))") }
        return dst
    }

    let outURL = URL(fileURLWithPath: args[2])
    try? FileManager.default.removeItem(at: outURL)
    let writer = try! AVAssetWriter(outputURL: outURL, fileType: .mov)
    let outFPS = Double(nominal > 0 ? nominal : 30) * 2
    let win = AVAssetWriterInput(mediaType: .video, outputSettings: [
        AVVideoCodecKey: AVVideoCodecType.hevc, AVVideoWidthKey: w, AVVideoHeightKey: h,
        AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: Int(Double(w * h) * outFPS * 0.2),
                                          AVVideoExpectedSourceFrameRateKey: outFPS],
    ])
    win.expectsMediaDataInRealTime = false
    win.transform = transform
    let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: win, sourcePixelBufferAttributes: encAttrs)
    writer.add(win)
    reader.startReading()
    writer.startWriting()
    writer.startSession(atSourceTime: .zero)

    func write(_ buf: CVPixelBuffer, _ pts: CMTime) {
        let out = convert(buf, encPool)
        while !win.isReadyForMoreMediaData { usleep(2000) }
        if !adaptor.append(out, withPresentationTime: pts) { fail("falha ao gravar: \(writer.error?.localizedDescription ?? "?")") }
    }

    var last: CVPixelBuffer?, lastPTS = CMTime.zero, t0: CMTime?
    let total = max(duration.seconds, 0.001)
    var reported = -1.0
    while let sample = rout.copyNextSampleBuffer() {
        guard let img = CMSampleBufferGetImageBuffer(sample) else { continue }
        if t0 == nil { t0 = CMSampleBufferGetPresentationTimeStamp(sample) }
        let pts = CMTimeSubtract(CMSampleBufferGetPresentationTimeStamp(sample), t0!)
        let cur = convert(img, srcPool)
        if let prev = last {
            // quadro novo no meio do caminho entre o anterior e o atual
            let mid = CMTimeMultiplyByFloat64(CMTimeAdd(lastPTS, pts), multiplier: 0.5)
            let dst = VTFrameProcessorFrame(buffer: newBuffer(midPool), presentationTimeStamp: mid)!
            let params = VTFrameRateConversionParameters(
                sourceFrame: VTFrameProcessorFrame(buffer: prev, presentationTimeStamp: lastPTS)!,
                nextFrame: VTFrameProcessorFrame(buffer: cur, presentationTimeStamp: pts)!,
                opticalFlow: nil, interpolationPhase: [0.5], submissionMode: .sequential, destinationFrames: [dst])!
            let sem = DispatchSemaphore(value: 0)
            var failure: Error?
            processor.process(parameters: params) { _, err in failure = err; sem.signal() }
            if sem.wait(timeout: .now() + 60) == .timedOut { fail("a IA de vídeo não respondeu") }
            if let e = failure { fail("a IA de vídeo falhou: \(e.localizedDescription)") }
            write(dst.buffer, mid)
        }
        write(cur, pts)
        last = cur; lastPTS = pts
        let p = min(0.999, pts.seconds / total)
        if p - reported >= 0.01 { reported = p; print(String(format: "PROG %.3f", p)); fflush(stdout) }
    }
    if reader.status == .failed { fail("falha ao ler o vídeo: \(reader.error?.localizedDescription ?? "?")") }
    processor.endSession()
    win.markAsFinished()
    let done = DispatchSemaphore(value: 0)
    writer.finishWriting { done.signal() }
    done.wait()
    if writer.status != .completed { fail("falha ao finalizar: \(writer.error?.localizedDescription ?? "?")") }
    print("PROG 1.000")
}

// o trabalho roda fora da thread principal: a IA de vídeo entrega respostas pela fila principal
Thread { work(); exit(0) }.start()
dispatchMain()
