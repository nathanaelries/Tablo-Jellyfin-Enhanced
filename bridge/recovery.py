from pathlib import Path

def integrate(source):
    def change(old, new):
        nonlocal source
        assert source.count(old) == 1, old
        source = source.replace(old, new)

    change('async function readCreds() {', '''let recovery;

async function readCreds() {''')
    change('''    } else {
        return;
    }
};

/**
 * Creates XML guide''', '''    }
    if (!recovery && process.env.TABLO_REDISCOVER === 'true') {
        recovery = require('./recovery').createRecovery({
            credentials: CREDS_DATA, file: CONST.CREDS_FILE,
            codec: Encryption, date: JSDate, log: message => Logger.info(message)
        });
        recovery.start();
    }
};

/**
 * Creates XML guide''')
    change('    return await makeTabloRequest(method, host, path, method == "POST" ? JSON.stringify(dataIn) : "", headers, params);',
           '''    const send = address => makeTabloRequest(method, address, path,
        method == "POST" ? JSON.stringify(dataIn) : "", { ...headers }, params);
    if (recovery && method === 'POST' && path.endsWith('/watch')) {
        return recovery.tune(send);
    }
    return send(host);''')
    return source
