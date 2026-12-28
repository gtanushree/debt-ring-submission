# The live version

Whoever presses **Run it live** gets a network of their own on our server: a record, a screen and four shops, started by the same `start.py` as on a laptop.

    browser → worker.js (Cloudflare) → door.py (a container at AWS Lightsail) → the visitor's own screen.py → the shops

- `door.py` starts the networks, gives one to every visitor, sends each press to the right one, and switches off what nobody uses any more.
- `Dockerfile` puts the door and the project into one container. `Dockerfile.dockerignore` names the few files that may go in.
- `worker.js` passes a visitor's presses on to the door, with a password that only the two of them know. It also sends parts of a film, because Safari asks for that.
- `wrangler.jsonc` tells Cloudflare which files belong to the Worker. `video.html` is the page around the film.
- `put_online.sh` collects the page and the films, and sends them to Cloudflare together with the Worker.

There is no Anthropic key on the server. Claude's answers are the saved ones in `answers/`, and the page says so.

## How many visitors fit

Measured in the container, with one processor and 2 GB: a network needs 250 MB when it is new and up to 280 MB after somebody has played everything. The door itself needs 40 MB. Five networks that all play at the same time need 1.4 GB together, so `PLACES` is 5. A network opens in about six seconds. The free places are filled in advance, so a visitor waits for that only in a full house and in the first half minute after the container starts.

When all five are taken, the one that was quiet for longest has to go, if that was at least five minutes. After twenty quiet minutes a network goes in any case.

## Try it on this computer

In the folder of the project, with Docker running:

    docker build -f online/Dockerfile -t debt-ring .
    docker run --rm --name debt-ring-door --cpus 1 --memory 2g -e DOOR_KEY=only-for-a-test -p 127.0.0.1:18081:8080 debt-ring

In a second window, the Worker. It must be https, because the page only looks for the door there:

    cd online
    rm -rf public && cp -R ../page public && echo '{}' > films.json
    printf 'DOOR="http://127.0.0.1:18081"\nDOOR_KEY="only-for-a-test"\n' > .dev.vars
    npx wrangler@4.177.0 dev --local --port 18080 --local-protocol https

Open https://127.0.0.1:18080 and accept the certificate that wrangler made itself. Ctrl+C stops both. Delete `.dev.vars` afterwards.

## Put it online

The container first. Lightsail only runs images for `linux/amd64`. `push-container-image` needs the plugin `lightsailctl` (on a Mac: `brew install aws/tap/lightsailctl`). Think of a long password, and use the same one in both places.

    docker build --platform linux/amd64 --provenance=false -f online/Dockerfile -t debt-ring .
    aws lightsail create-container-service --service-name debt-ring --power medium --scale 1
    aws lightsail push-container-image --service-name debt-ring --label door --image debt-ring
    aws lightsail create-container-service-deployment --service-name debt-ring \
      --containers '{"door": {"image": ":debt-ring.door.latest", "ports": {"8080": "HTTP"}, "environment": {"DOOR_KEY": "THE PASSWORD"}}}' \
      --public-endpoint '{"containerName": "door", "containerPort": 8080, "healthCheck": {"path": "/health", "intervalSeconds": 15, "timeoutSeconds": 10, "unhealthyThreshold": 5}}'
    aws lightsail get-container-services --service-name debt-ring --query 'containerServices[0].[state, url]'

`medium` is one processor and 2 GB, as in the measurement above. If the page feels slow, `aws lightsail update-container-service --service-name debt-ring --power large` gives it two. `scale` must stay 1: with two containers, a visitor's next press could reach the one that does not know them. The health check is patient, because Amazon starts the container again when it fails, and then every visitor loses their network.

When the state is `RUNNING`, tell the Worker the address and the password, and send the page:

    cd online
    npx wrangler@4.177.0 secret put DOOR
    npx wrangler@4.177.0 secret put DOOR_KEY
    FILM=../debt-ring.mp4 SHORT=../debt-ring-60s.mp4 ./put_online.sh

The link appears by itself as soon as the door answers.

## Take it down again

    aws lightsail delete-container-service --service-name debt-ring
    npx wrangler@4.177.0 secret delete DOOR

The service costs money until it is deleted, also when nobody uses it. Without the door the link disappears, and the page is the replay again. To take the page away too: `npx wrangler@4.177.0 delete`.
